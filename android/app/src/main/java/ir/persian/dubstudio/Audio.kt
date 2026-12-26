package ir.persian.dubstudio

import java.io.File
import java.io.RandomAccessFile
import kotlin.math.*

object Audio {
    /** Pitch-preserving time stretch (WSOLA). tempo > 1 = faster/shorter. Output length is exact. */
    fun tempo(x: FloatArray, tempo: Double, sr: Int): FloatArray {
        if (abs(tempo - 1.0) < 0.003 || x.size < sr / 4) return x
        val n = ((sr * 0.032).toInt()) and 1.inv()
        val hs = n / 2
        val seek = (sr * 0.010).toInt()
        val ha = hs * tempo
        val xp = x.copyOf(x.size + n * 3)
        val target = Math.round(x.size / tempo).toInt()
        val out = FloatArray(target + n * 2)
        val win = FloatArray(n) { (0.5 - 0.5 * cos(2.0 * PI * it / n)).toFloat() }
        for (i in 0 until n) out[i] += xp[i] * win[i]
        var prev = 0
        var k = 1
        while (k * hs + n < out.size) {
            val ideal = (k * ha).toInt()
            val natural = prev + hs
            if (ideal - seek > x.size || natural + n > xp.size) break
            var best = ideal.coerceIn(0, xp.size - n)
            var bestScore = -Double.MAX_VALUE
            val lo = maxOf(0, ideal - seek); val hi = minOf(xp.size - n, ideal + seek)
            var s = lo
            while (s <= hi) {
                var dot = 0.0
                var i = 0
                while (i < n) { dot += xp[s + i] * xp[natural + i]; i += 2 }
                if (dot > bestScore) { bestScore = dot; best = s }
                s++
            }
            val o = k * hs
            for (i in 0 until n) out[o + i] += xp[best + i] * win[i]
            prev = best
            k++
        }
        return out.copyOf(target)
    }

    fun trimSilence(x: FloatArray, sr: Int, keep: Double = 0.02): FloatArray {
        if (x.isEmpty()) return x
        var peak = 0f
        for (v in x) peak = maxOf(peak, abs(v))
        if (peak < 1e-7f) return x
        val thr = minOf(0.004, maxOf(1e-5, peak * 0.025))
        val a = x.indexOfFirst { abs(it) > thr }
        val b = x.indexOfLast { abs(it) > thr }
        if (a < 0) return x
        val k = (keep * sr).toInt()
        val out = x.copyOfRange(maxOf(a - k, 0), minOf(b + k + 1, x.size))
        return if (out.size < (0.04 * sr).toInt()) x else out
    }

    fun writeWav(file: File, samples: FloatArray, sr: Int) {
        RandomAccessFile(file, "rw").use { f ->
            f.setLength(0)
            val dataLen = samples.size * 2
            fun le32(v: Int) = byteArrayOf(v.toByte(), (v shr 8).toByte(), (v shr 16).toByte(), (v shr 24).toByte())
            fun le16(v: Int) = byteArrayOf(v.toByte(), (v shr 8).toByte())
            f.write("RIFF".toByteArray()); f.write(le32(36 + dataLen)); f.write("WAVEfmt ".toByteArray())
            f.write(le32(16)); f.write(le16(1)); f.write(le16(1)); f.write(le32(sr)); f.write(le32(sr * 2))
            f.write(le16(2)); f.write(le16(16)); f.write("data".toByteArray()); f.write(le32(dataLen))
            val buf = ByteArray(8192 * 2)
            var i = 0
            while (i < samples.size) {
                val m = minOf(8192, samples.size - i)
                for (j in 0 until m) {
                    val v = (samples[i + j].coerceIn(-1f, 1f) * 32767f).toInt()
                    buf[2 * j] = v.toByte(); buf[2 * j + 1] = (v shr 8).toByte()
                }
                f.write(buf, 0, m * 2); i += m
            }
        }
    }
}

object FaText {
    private val ones = listOf("صفر", "یک", "دو", "سه", "چهار", "پنج", "شش", "هفت", "هشت", "نه", "ده", "یازده", "دوازده",
        "سیزده", "چهارده", "پانزده", "شانزده", "هفده", "هجده", "نوزده")
    private val tens = listOf("", "", "بیست", "سی", "چهل", "پنجاه", "شصت", "هفتاد", "هشتاد", "نود")
    private val hund = listOf("", "صد", "دویست", "سیصد", "چهارصد", "پانصد", "ششصد", "هفتصد", "هشتصد", "نهصد")
    private val scale = listOf("", "هزار", "میلیون", "میلیارد", "تریلیون")

    private fun below1000(v: Int): String {
        var n = v; val p = ArrayList<String>()
        if (n >= 100) { p.add(hund[n / 100]); n %= 100 }
        if (n >= 20) { p.add(tens[n / 10]); if (n % 10 != 0) p.add(ones[n % 10]) } else if (n > 0) p.add(ones[n])
        return p.joinToString(" و ")
    }

    fun num(value: Long): String {
        if (value < 0) return "منفی " + num(-value)
        if (value == 0L) return ones[0]
        var n = value; var si = 0; val groups = ArrayList<String>()
        while (n > 0 && si < scale.size) {
            val r = (n % 1000).toInt(); n /= 1000
            if (r != 0) {
                var ph = below1000(r)
                if (scale[si] == "هزار" && r == 1) ph = "هزار" else if (scale[si].isNotEmpty()) ph = "$ph ${scale[si]}"
                groups.add(ph)
            }
            si++
        }
        return groups.reversed().joinToString(" و ")
    }

    private val digits = mapOf('۰' to '0', '۱' to '1', '۲' to '2', '۳' to '3', '۴' to '4', '۵' to '5', '۶' to '6', '۷' to '7', '۸' to '8', '۹' to '9')
    private val numRe = Regex("""\d[\d,]*(?:\.\d+)?\s*[%٪]?""")

    fun clean(raw: String): String {
        var t = raw.replace(Regex("<[^>]+>|\\{[^}]*\\}"), " ")
            .replace('ي', 'ی').replace('ك', 'ک').replace("ـ", "").replace("\u200f", "").replace("\u200e", "")
        t = t.map { digits[it] ?: it }.joinToString("")
        t = numRe.replace(t) { m ->
            var s = m.value.replace(" ", ""); val pct = s.endsWith("%") || s.endsWith("٪")
            if (pct) s = s.dropLast(1)
            s = if (Regex("""\d{1,3}(,\d{3})+""").matches(s)) s.replace(",", "") else s.replace(",", ".")
            val parts = s.split(".")
            val w = num(parts[0].toLongOrNull() ?: 0L) +
                (if (parts.size > 1) " ممیز " + parts[1].map { ones[it - '0'] }.joinToString(" ") else "")
            w + if (pct) " درصد" else ""
        }
        t = t.replace(Regex("\\s+"), " ").trim()
        if (!Regex("[\\p{L}\\p{N}]").containsMatchIn(t)) return ""
        if (!Regex("[.!?؟…:؛]$").containsMatchIn(t)) t += "."
        return t
    }
}
