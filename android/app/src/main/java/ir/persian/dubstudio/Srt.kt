package ir.persian.dubstudio

data class Cue(var index: Int, var start: Double, var end: Double, var text: String)

const val TRANSLATE_PROMPT =
    "این فایل SRT مربوط به یک ویدیوی آموزشی است و ترجمه‌ی آن قرار است با صدای مصنوعی فارسی خوانده شود. " +
    "بدون تغییر شماره‌ها و تایم‌کدها، متن هر بخش را به فارسی روان، طبیعی و علمی ترجمه کن. " +
    "جمله‌ها کوتاه و گفتاری باشند و طول ترجمه تا حد امکان با زمان همان بخش متناسب باشد. " +
    "اصطلاحات تخصصی انگلیسی را با نوشتار فارسی بیاور (مثلاً «پایتون») و عددها را با حروف بنویس. " +
    "شماره‌ها، تایم‌کدها، ترتیب و تعداد بخش‌ها باید دقیقاً حفظ شوند. خروجی فقط خود فایل SRT باشد."

object Srt {
    private val TIME = Regex("""^\s*(\d+:\d{2}:\d{2}[,.]\d{1,3})\s*-->\s*(\d+:\d{2}:\d{2}[,.]\d{1,3})(?:\s+.*)?\s*$""")
    private val STAMP = Regex("""^(\d+):(\d{2}):(\d{2})[,.](\d{1,3})$""")

    private fun sec(s: String): Double {
        val m = STAMP.matchEntire(s.trim()) ?: throw IllegalArgumentException("تایم‌کد نامعتبر: $s")
        val (h, mi, se, ms) = m.destructured
        return h.toInt() * 3600 + mi.toInt() * 60 + se.toInt() + ms.padEnd(3, '0').toInt() / 1000.0
    }

    fun parse(raw: String): List<Cue> {
        val text = raw.replace("\uFEFF", "").replace("\r\n", "\n").replace("\r", "\n")
            .lines().filterNot { it.trim().startsWith("```") }.joinToString("\n").trim()
        if (text.isEmpty()) throw IllegalArgumentException("فایل SRT خالی است.")
        val cues = ArrayList<Cue>()
        Regex("\n\\s*\n").split(text).forEachIndexed { n, block ->
            val lines = block.split("\n")
            val tp = lines.indexOfFirst { "-->" in it }
            if (tp < 0) throw IllegalArgumentException("بلوک ${n + 1} خط تایم‌کد ندارد.")
            val m = TIME.matchEntire(lines[tp]) ?: throw IllegalArgumentException("تایم‌کد بلوک ${n + 1} نامعتبر است: ${lines[tp]}")
            val before = lines.take(tp).map { it.trim() }.filter { it.isNotEmpty() }
            val idx = if (before.isEmpty()) cues.size + 1
            else before.singleOrNull()?.toIntOrNull() ?: throw IllegalArgumentException("شماره‌ی بلوک ${n + 1} نامعتبر است.")
            val s = sec(m.groupValues[1]); val e = sec(m.groupValues[2])
            if (e <= s) throw IllegalArgumentException("زمان پایان بخش $idx باید بعد از آغاز باشد.")
            val body = lines.drop(tp + 1).joinToString("\n").trim()
            if (body.isEmpty()) throw IllegalArgumentException("متن بخش $idx خالی است.")
            cues.add(Cue(idx, s, e, body))
        }
        if (cues.map { it.index }.toSet().size != cues.size) throw IllegalArgumentException("شماره‌ی بخش‌ها تکراری است.")
        return cues
    }

    fun fmt(t: Double): String {
        var ms = Math.round(t * 1000)
        val h = ms / 3_600_000; ms %= 3_600_000
        val m = ms / 60_000; ms %= 60_000
        val s = ms / 1000; ms %= 1000
        return "%02d:%02d:%02d,%03d".format(h, m, s, ms)
    }

    fun write(cues: List<Cue>): String =
        cues.joinToString("\n") { "${it.index}\n${fmt(it.start)} --> ${fmt(it.end)}\n${it.text.trim()}\n" }

    fun compare(a: List<Cue>, b: List<Cue>, tol: Double = 0.05): List<String> {
        val p = ArrayList<String>()
        if (a.size != b.size) p.add("تعداد بخش‌ها فرق دارد: اصلی ${a.size}، فارسی ${b.size}")
        for ((i, pair) in a.zip(b).withIndex()) {
            val (x, y) = pair
            if (x.index != y.index) p.add("شماره‌ی بخش ${i + 1} تغییر کرده (${x.index} ← ${y.index})")
            if (Math.abs(x.start - y.start) > tol || Math.abs(x.end - y.end) > tol) p.add("تایم‌کد بخش ${x.index} تغییر کرده")
            if (p.size >= 8) { p.add("…"); break }
        }
        return p
    }

    /** Sorted, non-overlapping, inside the video; cues too short to hold speech merge into a neighbour. */
    fun repair(cues: List<Cue>, duration: Double, minSlot: Double = 0.3): List<Cue> {
        val items = cues.filter { it.text.isNotBlank() && it.end > it.start && it.start >= 0 && it.start < duration }.sortedBy { it.start }
        val merged = ArrayList<Cue>()
        for (c in items) {
            val prev = merged.lastOrNull()
            if (prev != null && c.start - prev.start < minSlot) {
                prev.text = prev.text.trimEnd() + " " + c.text.trim(); prev.end = maxOf(prev.end, c.end)
            } else merged.add(Cue(c.index, c.start, c.end, c.text.trim()))
        }
        while (merged.size > 1 && duration - merged.last().start < minSlot) {
            val last = merged.removeAt(merged.size - 1)
            merged.last().text = merged.last().text.trimEnd() + " " + last.text
            merged.last().end = maxOf(merged.last().end, last.end)
        }
        for ((i, c) in merged.withIndex()) {
            val next = if (i + 1 < merged.size) merged[i + 1].start else duration
            c.end = minOf(c.end, next, duration); c.index = i + 1
        }
        return merged
    }
}
