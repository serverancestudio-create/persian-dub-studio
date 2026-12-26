package ir.persian.dubstudio

import android.content.Context
import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.File
import java.nio.LongBuffer
import java.text.Normalizer

/**
 * Fully offline English → Persian translation with NLLB-200 distilled 600M
 * (ONNX quantized encoder/decoder, greedy decoding, SentencePiece-BPE
 * tokenizer reconstructed from tokenizer.json — the same files used by the
 * CTranslate2 desktop edition).
 */
object Nllb {
    private const val SRC_LANG = "eng_Latn"
    private const val TGT_LANG = "pes_Arab"
    private const val EOS_ID = 2L
    private const val MAX_NEW_TOKENS = 96

    private class Tokenizer(json: JSONObject) {
        private val vocab = HashMap<String, Int>()
        private val idToToken = HashMap<Int, String>()
        private val ranks = HashMap<String, Int>()
        private val added = HashMap<String, Int>()

        init {
            val model = json.getJSONObject("model")
            val vocabArray = model.getJSONArray("vocab")
            for (i in 0 until vocabArray.length()) {
                val entry = vocabArray.getJSONArray(i)
                val piece = entry.getString(0)
                vocab[piece] = i
                idToToken[i] = piece
            }
            val merges = model.getJSONArray("merges")
            for (i in 0 until merges.length()) {
                val pair = merges.getString(i)
                ranks[pair] = i
            }
            val addedTokens = json.optJSONArray("added_tokens")
            if (addedTokens != null) {
                for (i in 0 until addedTokens.length()) {
                    val obj = addedTokens.getJSONObject(i)
                    added[obj.getString("content")] = obj.getInt("id")
                }
            }
        }

        fun idOf(token: String): Long = (added[token] ?: vocab[token] ?: 3).toLong()

        fun tokenOf(id: Int): String? = idToToken[id]

        /** SentencePiece-style encoding (metaspace + NFKC + BPE merges). */
        fun encode(text: String): List<Long> {
            val normalized = Normalizer.normalize(text, Normalizer.Form.NFKC)
                .replace(Regex("\\s+"), " ").trim()
            if (normalized.isEmpty()) return listOf(idOf(SRC_LANG), EOS_ID)
            val out = ArrayList<Long>()
            out.add(idOf(SRC_LANG))
            for (word in normalized.split(' ')) {
                out.addAll(encodeWord("▁" + word))
            }
            out.add(EOS_ID)
            return out
        }

        private fun encodeWord(word: String): List<Long> {
            var symbols = word.map { it.toString() }.toMutableList()
            while (symbols.size > 1) {
                var bestRank = Int.MAX_VALUE
                var bestPair: Pair<String, String>? = null
                var bestIndex = -1
                for (i in 0 until symbols.size - 1) {
                    val key = symbols[i] + " " + symbols[i + 1]
                    val r = ranks[key] ?: continue
                    if (r < bestRank) {
                        bestRank = r; bestPair = symbols[i] to symbols[i + 1]; bestIndex = i
                    }
                }
                if (bestPair == null) break
                val merged = bestPair.first + bestPair.second
                symbols = ArrayList(symbols).also { list ->
                    val removed = ArrayList<String>()
                    var i = 0
                    while (i < list.size) {
                        if (i < list.size - 1 && list[i] == bestPair.first && list[i + 1] == bestPair.second) {
                            removed.add(merged); i += 2
                        } else { removed.add(list[i]); i += 1 }
                    }
                    list.clear(); list.addAll(removed)
                }
            }
            return symbols.map { (vocab[it] ?: added[it] ?: 3).toLong() }
        }

        fun decode(ids: List<Long>): String {
            val sb = StringBuilder()
            for (id in ids) {
                val token = idToToken[id.toInt()] ?: continue
                if (token.startsWith("<")) continue
                if (token.length >= 6 && token.endsWith("_Latn") || token.endsWith("_Arab") || token.endsWith("_Cyrl") ||
                    token.endsWith("_Deva") || token.endsWith("_Hans") || token.endsWith("_Jpan") || token.endsWith("_Hang")) continue
                sb.append(token.replace('▁', ' '))
            }
            return sb.toString().trim()
        }
    }

    suspend fun translate(
        ctx: Context,
        cues: List<Cue>,
        progress: (Int) -> Unit,
        log: (String) -> Unit,
    ): List<Cue> = withContext(Dispatchers.Default) {
        val dir = Models.nllbDir(ctx)
        val encoderFile = File(dir, Models.NLLB_ENCODER)
        val decoderFile = File(dir, Models.NLLB_DECODER)
        val tokenizerFile = File(dir, Models.NLLB_TOKENIZER)
        if (!encoderFile.isFile || !decoderFile.isFile || !tokenizerFile.isFile) {
            throw RuntimeException("مدل NLLB کامل نیست. فایل‌های encoder/decoder/tokenizer را در ${dir.absolutePath} بگذارید.")
        }
        val tokenizer = Tokenizer(JSONObject(tokenizerFile.readText()))
        val env = OrtEnvironment.getEnvironment()
        val options = OrtSession.SessionOptions().apply {
            setOptimizationLevel(OrtSession.SessionOptions.OptLevel.ALL_OPT)
            setIntraOpNumThreads(2)
        }
        val encoder = env.createSession(encoderFile.absolutePath, options)
        val decoder = env.createSession(decoderFile.absolutePath, options)
        try {
            val out = ArrayList<Cue>()
            for ((index, cue) in cues.withIndex()) {
                val text = translateText(env, encoder, decoder, tokenizer, cue.text)
                out.add(Cue(cue.index, cue.start, cue.end, text))
                progress((index + 1) * 100 / maxOf(1, cues.size))
                log("ترجمه ${cue.index}: ${text.take(42)}…")
            }
            out
        } finally {
            encoder.close(); decoder.close(); options.close()
        }
    }

    private fun translateText(
        env: OrtEnvironment,
        encoder: OrtSession,
        decoder: OrtSession,
        tokenizer: Tokenizer,
        text: String,
    ): String {
        val sourceIds = tokenizer.encode(text)
        val srcShape = longArrayOf(1, sourceIds.size.toLong())
        val srcTensor = OnnxTensor.createTensor(env, LongBuffer.wrap(sourceIds.toLongArray()), srcShape)
        val maskTensor = OnnxTensor.createTensor(env, LongBuffer.wrap(LongArray(sourceIds.size) { 1L }), srcShape)
        val encoderOut = encoder.run(mapOf("input_ids" to srcTensor, "attention_mask" to maskTensor))
        val hidden = encoderOut.get(0)

        val generated = ArrayList<Long>().apply { add(tokenizer.idOf(TGT_LANG)) }
        var step = 0
        try {
            while (step < MAX_NEW_TOKENS) {
                val ids = generated.toLongArray()
                val idsTensor = OnnxTensor.createTensor(env, LongBuffer.wrap(ids), longArrayOf(1, ids.size.toLong()))
                val inputs = HashMap<String, OnnxTensor>()
                inputs["input_ids"] = idsTensor
                inputs.getOrPut("encoder_attention_mask") { maskTensor }
                for (name in decoder.inputNames) {
                    when {
                        name == "encoder_hidden_states" -> inputs[name] = hidden as OnnxTensor
                        name == "encoder_attention_mask" -> inputs[name] = maskTensor
                        name == "input_ids" -> inputs[name] = idsTensor
                    }
                }
                val result = decoder.run(inputs)
                val logits = result.get(0).value as Array<Array<FloatArray>>
                val last = logits[0][logits[0].size - 1]
                var bestId = 0
                var bestScore = Float.NEGATIVE_INFINITY
                for (id in last.indices) {
                    if (last[id] > bestScore) { bestScore = last[id]; bestId = id }
                }
                idsTensor.close()
                result.close()
                if (bestId.toLong() == EOS_ID) break
                generated.add(bestId.toLong())
                step++
            }
        } finally {
            srcTensor.close(); maskTensor.close(); encoderOut.close()
        }
        return tokenizer.decode(generated.drop(1)).ifBlank { text }
    }
}
