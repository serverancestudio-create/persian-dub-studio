package ir.persian.dubstudio

import android.content.ContentValues
import android.content.Context
import android.net.Uri
import android.os.Environment
import android.os.Handler
import android.os.Looper
import android.provider.MediaStore
import androidx.annotation.OptIn
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.common.audio.SpeedProvider
import androidx.media3.common.util.UnstableApi
import androidx.media3.transformer.*
import com.k2fsa.sherpa.onnx.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import java.io.File
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

object Dubber {
    /** Transcribe → translate (NLLB local) → synthesize → sync → render. 100% offline. */
    suspend fun dub(
        ctx: Context, videoUri: Uri, duration: Double, lang: String, voice: String,
        progress: (Int) -> Unit, log: (String) -> Unit,
    ): Uri {
        log("تشخیص گفتار آفلاین (Whisper Base) …")
        val original = Asr.transcribe(ctx, videoUri, lang, duration, { progress(it * 18 / 100) }, log)
        log("ترجمهٔ آفلاین ${original.size} بخش با NLLB-200 …")
        val persian = Nllb.translate(ctx, original, { progress(18 + it * 17 / 100) }, log)
        for (c in persian) require(c.end <= duration + 1e-3) { "زیرنویس ${c.index} بعد از پایان ویدیو است." }

        val work = File(ctx.cacheDir, "dub").apply { deleteRecursively(); mkdirs() }
        val clips = ArrayList<FloatArray>(); var sr = 22050
        withContext(Dispatchers.Default) {
            val dir = Models.voiceDir(ctx, voice)
            val model = Models.find(dir) { it.name.endsWith(".onnx") } ?: throw RuntimeException("مدل صدا پیدا نشد.")
            val tokens = Models.find(dir) { it.name == "tokens.txt" } ?: throw RuntimeException("tokens.txt مدل صدا پیدا نشد.")
            val data = File(dir, "espeak-ng-data").let { if (it.isDirectory) it else Models.find(dir) { f -> f.name == "phontab" }?.parentFile ?: it }
            log("بارگذاری موتور گفتار …")
            val tts = OfflineTts(config = OfflineTtsConfig(model = OfflineTtsModelConfig(
                vits = OfflineTtsVitsModelConfig(model = model.path, tokens = tokens.path, dataDir = data.path),
                numThreads = 2, debug = false, provider = "cpu")))
            sr = tts.sampleRate()
            log("تولید صدای فارسی برای ${persian.size} بخش …")
            for ((i, cue) in persian.withIndex()) {
                val text = FaText.clean(cue.text)
                val parts = text.split(Regex("(?<=[.!?؟…؛:])\\s+")).filter { it.isNotBlank() }
                    .map { tts.generate(text = it, sid = 0, speed = 1.0f).samples }
                val all = FloatArray(parts.sumOf { it.size }); var o = 0
                for (p in parts) { p.copyInto(all, o); o += p.size }
                log("بخش ${cue.index}: ${text.length} حرف ← ${all.size} نمونه")
                clips.add(if (all.isEmpty()) FloatArray(0) else Audio.trimSilence(all, sr))
                progress((i + 1) * 45 / persian.size)
            }
            tts.release()
        }
        if (clips.none { it.isNotEmpty() }) throw RuntimeException("برای هیچ بخشی صدا تولید نشد.")

        val plan = planSync(persian, clips.map { it.size.toDouble() / sr }, duration)
        plan.items.filter { it.warn.isNotEmpty() }.forEach { log("⚠ بخش ${it.index}: ${it.warn}") }
        log("همگام‌سازی: " + plan.items.groupingBy { it.mode }.eachCount().entries.joinToString(" | ") { "${it.key}: ${it.value}" })

        val wav = File(work, "speech.wav")
        withContext(Dispatchers.Default) {
            val total = Math.round(plan.newTotal * sr).toInt()
            val track = FloatArray(total)
            for ((i, item) in plan.items.withIndex()) {
                if (clips[i].isEmpty()) continue
                var s = Audio.tempo(clips[i], item.tempo, sr)
                val maxS = Math.floor(item.avail * sr).toInt()
                if (s.size > maxS) {
                    s = s.copyOf(maxS)
                    val f = minOf((0.035 * sr).toInt(), s.size)
                    for (k in 0 until f) s[s.size - f + k] *= 1f - k.toFloat() / f
                }
                val at = Math.round(item.newStart * sr).toInt()
                for (k in 0 until minOf(s.size, total - at)) track[at + k] += s[k]
                progress(45 + (i + 1) * 20 / plan.items.size)
            }
            var peak = 0f; for (v in track) peak = maxOf(peak, Math.abs(v))
            if (peak > 0.95f) { val g = 0.95f / peak; for (k in track.indices) track[k] *= g }
            Audio.writeWav(wav, track, sr)
        }

        log("رندر ویدیو …")
        val out = File(work, "out.mp4")
        render(ctx, videoUri, wav, plan, out) { progress(65 + it * 35 / 100) }
        val saved = saveToMovies(ctx, out)
        work.deleteRecursively()
        progress(100)
        return saved
    }

    @OptIn(UnstableApi::class)
    private suspend fun render(ctx: Context, video: Uri, wav: File, plan: Plan, out: File, onProgress: (Int) -> Unit) {
        withContext(Dispatchers.Main) {
            val segs = plan.segments
            val provider = object : SpeedProvider {
                private fun idx(timeUs: Long): Int {
                    val t = timeUs / 1e6
                    val i = segs.indexOfLast { it.start <= t + 1e-9 }
                    return if (i < 0) 0 else i
                }
                override fun getSpeed(timeUs: Long): Float = (1.0 / segs[idx(timeUs)].factor).toFloat()
                override fun getNextSpeedChangeTimeUs(timeUs: Long): Long {
                    val i = idx(timeUs)
                    return if (i + 1 < segs.size) (segs[i + 1].start * 1e6).toLong() else C.TIME_UNSET
                }
            }
            val videoItem = EditedMediaItem.Builder(MediaItem.fromUri(video)).setRemoveAudio(true).setSpeed(provider).build()
            val audioItem = EditedMediaItem.Builder(MediaItem.fromUri(Uri.fromFile(wav))).build()
            val composition = Composition.Builder(listOf(
                EditedMediaItemSequence.withVideoFrom(listOf(videoItem)),
                EditedMediaItemSequence.withAudioFrom(listOf(audioItem)))).build()
            out.delete()
            val transformer = Transformer.Builder(ctx).setVideoMimeType(MimeTypes.VIDEO_H264).setAudioMimeType(MimeTypes.AUDIO_AAC).build()
            var finished = false
            val poll = Handler(Looper.getMainLooper())
            val holder = ProgressHolder()
            suspendCancellableCoroutine<Unit> { cont ->
                transformer.addListener(object : Transformer.Listener {
                    override fun onCompleted(composition: Composition, exportResult: ExportResult) { finished = true; if (cont.isActive) cont.resume(Unit) }
                    override fun onError(composition: Composition, exportResult: ExportResult, exportException: ExportException) {
                        finished = true; if (cont.isActive) cont.resumeWithException(exportException)
                    }
                })
                transformer.start(composition, out.path)
                val tick = object : Runnable {
                    override fun run() {
                        if (finished) return
                        if (transformer.getProgress(holder) != Transformer.PROGRESS_STATE_NOT_STARTED) onProgress(holder.progress)
                        poll.postDelayed(this, 700)
                    }
                }
                poll.post(tick)
                cont.invokeOnCancellation { finished = true; transformer.cancel() }
            }
        }
    }

    private fun saveToMovies(ctx: Context, file: File): Uri {
        val name = "dub_${System.currentTimeMillis()}.mp4"
        val cv = ContentValues().apply {
            put(MediaStore.Video.Media.DISPLAY_NAME, name)
            put(MediaStore.Video.Media.MIME_TYPE, "video/mp4")
            put(MediaStore.Video.Media.RELATIVE_PATH, Environment.DIRECTORY_MOVIES + "/PersianDubStudio")
        }
        val uri = ctx.contentResolver.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, cv) ?: throw RuntimeException("ذخیره‌ی ویدیو ممکن نشد.")
        ctx.contentResolver.openOutputStream(uri)!!.use { o -> file.inputStream().use { it.copyTo(o) } }
        return uri
    }
}
