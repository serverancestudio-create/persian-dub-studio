package ir.persian.dubstudio

import android.content.Context
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.media.MediaMetadataRetriever
import android.net.Uri
import com.k2fsa.sherpa.onnx.*
import java.nio.ByteOrder

object Asr {
    fun videoDuration(ctx: Context, uri: Uri): Double {
        val r = MediaMetadataRetriever()
        try { r.setDataSource(ctx, uri); return (r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLong() ?: 0L) / 1000.0 }
        finally { r.release() }
    }

    /** Decode audio -> mono 16 kHz -> Silero VAD -> Whisper. Returns repaired cues. */
    fun transcribe(ctx: Context, uri: Uri, lang: String, duration: Double, progress: (Int) -> Unit, log: (String) -> Unit): List<Cue> {
        val vadFile = Models.requireFile(ctx, "silero_vad.onnx", "VAD")
        val wdir = Models.requireDir(ctx, Models.WHISPER, "Whisper")
        val onnx = wdir.walkTopDown().filter { it.isFile && it.name.endsWith(".onnx") }.toList()
        val enc = onnx.filter { "encoder" in it.name }.let { l -> l.firstOrNull { "int8" in it.name } ?: l.firstOrNull() }
        val dec = onnx.filter { "decoder" in it.name }.let { l -> l.firstOrNull { "int8" in it.name } ?: l.firstOrNull() }
        val tokens = Models.find(wdir) { it.name.endsWith("tokens.txt") }
        if (enc == null || dec == null || tokens == null) throw RuntimeException("فایل‌های مدل Whisper کامل نیست.")

        log("بارگذاری Whisper …")
        val rec = OfflineRecognizer(config = OfflineRecognizerConfig(
            featConfig = FeatureConfig(sampleRate = 16000, featureDim = 80),
            modelConfig = OfflineModelConfig(
                whisper = OfflineWhisperModelConfig(encoder = enc.path, decoder = dec.path, language = lang, task = "transcribe"),
                tokens = tokens.path, numThreads = 2, debug = false, provider = "cpu", modelType = "whisper"),
            decodingMethod = "greedy_search"))
        val vad = Vad(config = VadModelConfig(
            sileroVadModelConfig = SileroVadModelConfig(model = vadFile.path, threshold = 0.5f, minSilenceDuration = 0.45f,
                minSpeechDuration = 0.25f, windowSize = 512, maxSpeechDuration = 25f),
            sampleRate = 16000, numThreads = 1, provider = "cpu"))

        val cues = ArrayList<Cue>()
        fun drain() {
            while (!vad.empty()) {
                val seg = vad.front()
                val st = rec.createStream()
                st.acceptWaveform(seg.samples, 16000)
                rec.decode(st)
                val text = rec.getResult(st).text.trim()
                st.release()
                val s = seg.start / 16000.0
                if (text.isNotEmpty()) cues.add(Cue(cues.size + 1, s, s + seg.samples.size / 16000.0, text))
                vad.pop()
            }
        }

        val window = FloatArray(512); var wn = 0
        fun push(x: Float) { window[wn++] = x; if (wn == 512) { vad.acceptWaveform(window.copyOf()); wn = 0; drain() } }

        val ex = MediaExtractor(); ex.setDataSource(ctx, uri, null)
        val track = (0 until ex.trackCount).firstOrNull { ex.getTrackFormat(it).getString(MediaFormat.KEY_MIME)?.startsWith("audio/") == true }
            ?: throw RuntimeException("این ویدیو ترک صوتی ندارد.")
        ex.selectTrack(track)
        val fmt = ex.getTrackFormat(track)
        val codec = MediaCodec.createDecoderByType(fmt.getString(MediaFormat.KEY_MIME)!!)
        codec.configure(fmt, null, null, 0); codec.start()
        var sr = fmt.getInteger(MediaFormat.KEY_SAMPLE_RATE); var ch = fmt.getInteger(MediaFormat.KEY_CHANNEL_COUNT)
        val info = MediaCodec.BufferInfo()
        var inDone = false; var outDone = false
        var pos = 0.0; var lastY = 0f; var lastPct = -1
        try {
            while (!outDone) {
                if (!inDone) {
                    val i = codec.dequeueInputBuffer(10_000)
                    if (i >= 0) {
                        val n = ex.readSampleData(codec.getInputBuffer(i)!!, 0)
                        if (n < 0) { codec.queueInputBuffer(i, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM); inDone = true }
                        else { codec.queueInputBuffer(i, 0, n, ex.sampleTime, 0); ex.advance() }
                    }
                }
                val o = codec.dequeueOutputBuffer(info, 10_000)
                if (o == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                    val f = codec.outputFormat; sr = f.getInteger(MediaFormat.KEY_SAMPLE_RATE); ch = f.getInteger(MediaFormat.KEY_CHANNEL_COUNT)
                } else if (o >= 0) {
                    val sb = codec.getOutputBuffer(o)!!.order(ByteOrder.nativeOrder()).asShortBuffer()
                    val frames = info.size / 2 / ch
                    val step = sr / 16000.0
                    for (f in 0 until frames) {
                        var m = 0f
                        for (c in 0 until ch) m += sb.get(f * ch + c) / 32768f
                        m /= ch
                        // linear resample to 16 kHz
                        while (pos < 1.0) { push(lastY + (m - lastY) * pos.toFloat()); pos += step }
                        pos -= 1.0; lastY = m
                    }
                    if (info.presentationTimeUs > 0 && duration > 0) {
                        val pct = (info.presentationTimeUs / 1e6 / duration * 100).toInt().coerceIn(0, 99)
                        if (pct != lastPct) { lastPct = pct; progress(pct) }
                    }
                    codec.releaseOutputBuffer(o, false)
                    if (info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0) outDone = true
                }
            }
            vad.flush(); drain()
        } finally {
            runCatching { codec.stop() }; codec.release(); ex.release(); vad.release(); rec.release()
        }
        if (cues.isEmpty()) throw RuntimeException("هیچ گفتاری پیدا نشد؛ کیفیت صدا یا زبان را بررسی کنید.")
        return Srt.repair(cues, duration)
    }
}
