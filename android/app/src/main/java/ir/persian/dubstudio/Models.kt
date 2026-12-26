package ir.persian.dubstudio

import android.content.Context
import java.io.File

/**
 * Local-only model resolution. The app never touches the network: model folders
 * are copied once by the user into Android/data/ir.persian.dubstudio/files/models/.
 *
 * Expected layout (same files as the desktop edition):
 *   models/sherpa-onnx-whisper-base/   (*encoder*.onnx, *decoder*.onnx, tokens.txt)
 *   models/vits-piper-fa_IR-amir-medium/  (*.onnx, tokens.txt, espeak-ng-data/)
 *   models/vits-piper-fa_IR-ganji-medium/
 *   models/silero_vad.onnx
 *   models/nllb-200-distilled-600M-onnx/ (encoder_model_quantized.onnx,
 *                                        decoder_model_quantized.onnx, tokenizer.json)
 */
object Models {
    const val WHISPER = "sherpa-onnx-whisper-base"
    const val NLLB_ONNX = "nllb-200-distilled-600M-onnx"
    const val NLLB_ENCODER = "encoder_model_quantized.onnx"
    const val NLLB_DECODER = "decoder_model_quantized.onnx"
    const val NLLB_TOKENIZER = "tokenizer.json"

    fun voice(key: String) = if (key == "male") "vits-piper-fa_IR-amir-medium" else "vits-piper-fa_IR-ganji-medium"

    fun root(ctx: Context): File {
        val base = ctx.getExternalFilesDir(null) ?: ctx.filesDir
        return File(base, "models").apply { mkdirs() }
    }

    fun requireDir(ctx: Context, name: String, label: String): File {
        val dir = File(root(ctx), name)
        if (!dir.isDirectory) throw RuntimeException("پوشهٔ مدل $label پیدا نشد: ${dir.absolutePath}")
        return dir
    }

    fun voiceDir(ctx: Context, key: String): File = requireDir(ctx, voice(key), "صدای فارسی")

    fun requireFile(ctx: Context, name: String, label: String): File {
        val file = File(root(ctx), name)
        if (!file.isFile || file.length() < 64) throw RuntimeException("فایل مدل $label پیدا نشد: ${file.absolutePath}")
        return file
    }

    fun nllbDir(ctx: Context): File = requireDir(ctx, NLLB_ONNX, "مترجم NLLB")

    fun find(dir: File, pred: (File) -> Boolean): File? =
        dir.walkTopDown().filter { it.isFile && pred(it) }.sortedBy { it.name }.firstOrNull()

    data class Check(val title: String, val found: Boolean, val detail: String)

    fun status(ctx: Context): List<Check> {
        val rootDir = root(ctx)
        val nllbDir = File(rootDir, NLLB_ONNX)
        val whisperDir = File(rootDir, WHISPER)
        return listOf(
            Check("NLLB-200 مترجم",
                File(nllbDir, NLLB_ENCODER).isFile && File(nllbDir, NLLB_DECODER).isFile && File(nllbDir, NLLB_TOKENIZER).isFile,
                nllbDir.absolutePath),
            Check("Whisper Base", whisperDir.isDirectory && find(whisperDir) { it.name.endsWith("encoder") || it.name.contains("encoder") } != null, whisperDir.absolutePath),
            Check("Silero VAD", File(rootDir, "silero_vad.onnx").isFile, rootDir.absolutePath),
            Check("صدای فارسی (امیر / گنجی)",
                File(rootDir, voice("male")).isDirectory || File(rootDir, voice("female")).isDirectory,
                rootDir.absolutePath),
        )
    }
}
