package ir.persian.dubstudio

data class SyncSettings(
    val minTempo: Double = 0.90, val maxTempo: Double = 1.10, val hardMaxTempo: Double = 1.35,
    val maxVideoSlow: Double = 1.20, val maxVideoFast: Double = 0.87,
    val allowVideoSpeedup: Boolean = true, val margin: Double = 0.06,
)

class Item(val index: Int, val start: Double, val segEnd: Double, val length: Double) {
    var tempo = 1.0; var vfactor = 1.0; var mode = "tempo"; var warn = ""; var newStart = 0.0; var avail = 0.0
}

data class Seg(val start: Double, val end: Double, val factor: Double)
class Plan(val items: List<Item>, val segments: List<Seg>, val newTotal: Double) {
    val stretchesVideo get() = segments.any { Math.abs(it.factor - 1.0) > 1e-6 }
}

/** Direct port of the desktop planner: speech 90-110% first, then natural pause, then slight video change. */
fun planSync(cues: List<Cue>, lengths: List<Double>, videoDur: Double, st: SyncSettings = SyncSettings()): Plan {
    require(videoDur > 0) { "مدت ویدیو نامعتبر است." }
    require(cues.isNotEmpty() && cues.size == lengths.size) { "تعداد زیرنویس‌ها و صداهای ساخته‌شده یکسان نیست." }
    var prevStart = -1.0; var prevEnd = -1.0
    for ((pos0, cue) in cues.withIndex()) {
        val pos = pos0 + 1
        require(cue.start >= 0 && cue.end > cue.start) { "زمان‌بندی زیرنویس $pos نامعتبر است." }
        require(cue.start > prevStart) { "زیرنویس $pos به ترتیب زمانی نیست." }
        require(pos == 1 || cue.start >= prevEnd - 0.02) { "زیرنویس $pos با بخش قبلی هم‌پوشانی دارد." }
        require(cue.start < videoDur) { "زیرنویس $pos بعد از پایان ویدیو شروع می‌شود." }
        require(cue.end <= videoDur + 1e-3) { "زیرنویس $pos بعد از پایان ویدیو تمام می‌شود." }
        prevStart = cue.start; prevEnd = cue.end
    }
    val items = ArrayList<Item>()
    for ((i, cue) in cues.withIndex()) {
        val start = cue.start
        val segEnd = if (i + 1 < cues.size) cues[i + 1].start else videoDur
        val slot = segEnd - start
        require(slot > 0.02) { "فاصله‌ی زیرنویس ${cue.index} تا بخش بعدی بیش از حد کوتاه است." }
        val available = slot - st.margin
        require(available > 0.02) { "بازه‌ی زیرنویس ${cue.index} برای گفتار کافی نیست." }
        val declared = minOf(cue.end - start, available)
        val length = lengths[i]
        val item = Item(cue.index, start, segEnd, length)
        if (length <= 1e-5) item.mode = "silent"
        else {
            val required = length / declared
            if (required <= st.maxTempo) {
                item.tempo = maxOf(required, st.minTempo); item.mode = "tempo"
                if (st.allowVideoSpeedup && required < st.minTempo) {
                    val target = (length / st.minTempo + st.margin) / slot
                    val factor = maxOf(st.maxVideoFast, target)
                    if (factor < 0.98) { item.vfactor = factor; item.mode = "video-faster" }
                }
            } else if (length / available <= st.maxTempo) {
                item.tempo = maxOf(length / available, st.minTempo); item.mode = "gap"
            } else {
                val needed = (length / st.maxTempo + st.margin) / slot
                if (needed <= st.maxVideoSlow) {
                    item.tempo = st.maxTempo; item.vfactor = maxOf(1.0, needed); item.mode = "video-slower"
                } else {
                    item.vfactor = st.maxVideoSlow
                    item.avail = maxOf(slot * item.vfactor - st.margin, 0.0)
                    require(item.avail > 0) { "برای صدای زیرنویس ${cue.index} بازه‌ای نمی‌ماند." }
                    item.tempo = length / item.avail; item.mode = "video-slower+speed"
                    require(item.tempo <= st.hardMaxTempo + 1e-6) {
                        "متن زیرنویس ${cue.index} جا نمی‌شود؛ ترجمه‌ی این بخش را کوتاه‌تر کنید."
                    }
                    if (item.tempo > st.maxTempo + 1e-6) item.warn = "سرعت صدا به ${(item.tempo * 100).toInt()}٪ می‌رسد."
                }
            }
        }
        item.avail = maxOf(slot * item.vfactor - st.margin, 0.0)
        if (length > 1e-5 && length / item.tempo > item.avail + 0.02) error("بخش ${item.index} بدون برش جا نمی‌شود.")
        items.add(item)
    }
    val first = cues[0].start
    val raw = ArrayList<Seg>()
    if (first > 1e-6) raw.add(Seg(0.0, first, 1.0))
    var t = first
    for (it in items) { it.newStart = t; raw.add(Seg(it.start, it.segEnd, it.vfactor)); t += (it.segEnd - it.start) * it.vfactor }
    val merged = ArrayList<Seg>()
    for (s in raw) {
        val p = merged.lastOrNull()
        if (p != null && Math.abs(p.factor - 1.0) < 1e-6 && Math.abs(s.factor - 1.0) < 1e-6) merged[merged.size - 1] = Seg(p.start, s.end, 1.0)
        else merged.add(s)
    }
    return Plan(items, merged, t)
}
