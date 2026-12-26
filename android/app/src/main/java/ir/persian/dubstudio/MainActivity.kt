package ir.persian.dubstudio

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        setContent {
            StudioTheme {
                CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Rtl) { StudioApp() }
            }
        }
    }
}

@Composable
private fun StudioApp() {
    val ctx = LocalContext()
    val scope = rememberCoroutineScope()
    val logs = remember { mutableStateListOf("آماده — کاملاً آفلاین" ) }
    var videoUri by remember { mutableStateOf<Uri?>(null) }
    var videoName by remember { mutableStateOf("") }
    var duration by remember { mutableDoubleStateOf(0.0) }
    var lang by remember { mutableStateOf("en") }
    var voice by remember { mutableStateOf("male") }
    var busy by remember { mutableStateOf(false) }
    var progress by remember { mutableIntStateOf(0) }
    var stage by remember { mutableIntStateOf(-1) }
    var resultUri by remember { mutableStateOf<Uri?>(null) }
    var checks by remember { mutableStateOf(Models.status(ctx)) }

    fun log(msg: String) { logs.add(msg); if (logs.size > 80) logs.removeAt(0) }

    val pickVideo = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) {
            runCatching { ctx.contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION) }
            videoUri = uri
            videoName = uri.lastPathSegment?.substringAfterLast('/') ?: "video"
            duration = Asr.videoDuration(ctx, uri)
            resultUri = null
            stage = -1; progress = 0
            log("ویدیو انتخاب شد: $videoName (${duration.toInt()} ثانیه)")
        }
    }

    Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        Column(Modifier.fillMaxSize().systemBarsPadding()) {
            // Header
            Row(
                Modifier.fillMaxWidth().background(Panel).padding(horizontal = 18.dp, vertical = 14.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Box(
                    Modifier.size(42.dp).clip(RoundedCornerShape(13.dp)).background(Gold),
                    contentAlignment = Alignment.Center,
                ) { Text("پ", color = Color(0xFF131A24), fontWeight = FontWeight.Black, fontSize = 20.sp) }
                Spacer(Modifier.width(12.dp))
                Column(Modifier.weight(1f)) {
                    Text("پرشین داب استودیو", color = TextMain, fontWeight = FontWeight.ExtraBold, fontSize = 18.sp)
                    Text("دوبلهٔ آفلاین ویدیو · اندروید", color = TextMuted, fontSize = 11.sp)
                }
                Pill("۱۰۰٪ آفلاین", Success)
            }

            BoxWithConstraints(Modifier.fillMaxSize().padding(14.dp)) {
                val wide = maxWidth >= 760.dp
                val main = @Composable {
                    Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        // Input card
                        StudioCard(title = "ورودی ویدیو", kicker = "STEP 01") {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Column(Modifier.weight(1f)) {
                                    Text(if (videoUri == null) "هنوز ویدیویی انتخاب نشده" else videoName, color = TextMain, fontWeight = FontWeight.Bold)
                                    Text(
                                        if (videoUri == null) "ویدیو را انتخاب کنید (MP4/MKV/MOV)" else "مدت: ${duration.toInt()} ثانیه · آماده برای پردازش",
                                        color = TextDim, fontSize = 12.sp,
                                    )
                                }
                                Button(
                                    onClick = { pickVideo.launch(arrayOf("video/*")) },
                                    enabled = !busy,
                                    colors = ButtonDefaults.buttonColors(containerColor = Gold, contentColor = Color(0xFF1A1305)),
                                ) { Text(if (videoUri == null) "انتخاب ویدیو" else "تغییر ویدیو", fontWeight = FontWeight.Bold) }
                            }
                        }

                        // Pipeline card
                        StudioCard(title = "خط تولید دوبله", kicker = "STEP 02") {
                            StageRow(stage)
                            LinearProgressIndicator(
                                progress = { progress / 100f },
                                modifier = Modifier.fillMaxWidth().height(10.dp).clip(RoundedCornerShape(6.dp)),
                                color = Gold, trackColor = Bg,
                            )
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Text(
                                    when {
                                        busy && stage <= 0 -> "تشخیص گفتار Whisper Base …"
                                        busy && stage == 1 -> "ترجمهٔ آفلاین با NLLB-200 …"
                                        busy && stage == 2 -> "تولید صدای فارسی Piper …"
                                        busy && stage == 3 -> "همگام‌سازی و رندر ffmpeg/Media3 …"
                                        resultUri != null -> "دوبله با موفقیت کامل شد"
                                        else -> "آماده — مدل‌ها را بررسی کنید"
                                    },
                                    color = TextDim, fontSize = 12.sp,
                                )
                                Text("$progress٪", color = TextMuted, fontSize = 12.sp)
                            }
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Button(
                                    onClick = {
                                        val uri = videoUri ?: return@Button
                                        busy = true; progress = 0
                                        scope.launch {
                                            try {
                                                stage = 0
                                                resultUri = Dubber.dub(
                                                    ctx, uri, duration, lang.ifBlank { "en" }, voice,
                                                    progress = { p ->
                                                        progress = p
                                                        stage = when { p < 18 -> 0; p < 35 -> 1; p < 65 -> 2; else -> 3 }
                                                    },
                                                    log = { msg -> scope.launch(Dispatchers.Main) { log(msg) } },
                                                )
                                                stage = 4
                                                log("ذخیره در Movies/PersianDubStudio")
                                            } catch (e: Throwable) {
                                                log("⚠ ${e.message ?: e.toString()}")
                                            } finally { busy = false }
                                        }
                                    },
                                    enabled = !busy && videoUri != null,
                                    modifier = Modifier.weight(1f).height(48.dp),
                                    colors = ButtonDefaults.buttonColors(containerColor = Gold, contentColor = Color(0xFF1A1305), disabledContainerColor = PanelHi),
                                ) { Text(if (busy) "در حال پردازش…" else "شروع دوبله", fontWeight = FontWeight.ExtraBold, fontSize = 15.sp) }
                            }
                            resultUri?.let { uri ->
                                OutlinedButton(
                                    onClick = {
                                        ctx.startActivity(
                                            Intent.createChooser(
                                                Intent(Intent.ACTION_VIEW).setDataAndType(uri, "video/mp4").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION),
                                                "پخش ویدیو",
                                            )
                                        )
                                    },
                                    modifier = Modifier.fillMaxWidth(),
                                ) { Text("▶ پخش ویدیوی دوبله‌شده") }
                            }
                        }

                        // Log card
                        StudioCard(title = "گزارش زنده", kicker = "LIVE LOG") {
                            Column(Modifier.fillMaxWidth().heightIn(min = 120.dp, max = 210.dp).verticalScroll(rememberScrollState())) {
                                logs.takeLast(30).forEach { line ->
                                    Text(line, color = TextDim, fontSize = 11.sp, fontFamily = androidx.compose.ui.text.font.FontFamily.Monospace)
                                }
                            }
                        }
                    }
                }
                val side = @Composable {
                    Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        StudioCard(title = "تنظیمات سریع", kicker = "QUICK") {
                            Text("صدای فارسی", color = TextMuted, fontSize = 11.sp)
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                VoiceChip("امیر — مردانه", voice == "male", Modifier.weight(1f)) { voice = "male" }
                                VoiceChip("گنجی — زنانه", voice == "female", Modifier.weight(1f)) { voice = "female" }
                            }
                            Spacer(Modifier.height(6.dp))
                            OutlinedTextField(
                                value = lang, onValueChange = { lang = it.trim().take(8) },
                                label = { Text("زبان گفتار ویدیو (en, de, …)") },
                                singleLine = true, modifier = Modifier.fillMaxWidth(), enabled = !busy,
                            )
                        }
                        StudioCard(title = "سلامت مدل‌ها (آفلاین)", kicker = "OFFLINE") {
                            checks.forEach { c ->
                                Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(vertical = 3.dp)) {
                                    Box(Modifier.size(8.dp).clip(RoundedCornerShape(4.dp)).background(if (c.found) Success else Danger))
                                    Spacer(Modifier.width(8.dp))
                                    Column(Modifier.weight(1f)) {
                                        Text(c.title, color = TextMain, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                                        Text(if (c.found) "آماده" else "پیدا نشد: ${c.detail}", color = TextMuted, fontSize = 10.sp, maxLines = 2)
                                    }
                                }
                            }
                            TextButton(onClick = { checks = Models.status(ctx) }) { Text("بازبینی دوباره", color = Gold) }
                        }
                    }
                }
                if (wide) {
                    Row(Modifier.fillMaxSize(), horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                        Box(Modifier.weight(1.9f)) { main() }
                        Box(Modifier.weight(1f)) { side() }
                    }
                } else {
                    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        main(); side()
                    }
                }
            }
        }
    }
}

@Composable
private fun StudioCard(title: String, kicker: String, content: @Composable ColumnScope.() -> Unit) {
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(18.dp)).background(Panel)
            .border(1.dp, Color(0x16FFFFFF), RoundedCornerShape(18.dp)).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(title, color = TextMain, fontWeight = FontWeight.ExtraBold, fontSize = 15.sp, modifier = Modifier.weight(1f))
            Text(kicker, color = Teal, fontSize = 10.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.5.sp)
        }
        content()
    }
}

@Composable
private fun Pill(text: String, color: Color) {
    Box(Modifier.clip(RoundedCornerShape(10.dp)).background(color.copy(alpha = 0.14f)).padding(horizontal = 10.dp, vertical = 5.dp)) {
        Text(text, color = color, fontSize = 11.sp, fontWeight = FontWeight.Bold)
    }
}

@Composable
private fun VoiceChip(label: String, selected: Boolean, modifier: Modifier = Modifier, onClick: () -> Unit) {
    OutlinedButton(
        onClick = onClick, modifier = modifier,
        colors = ButtonDefaults.outlinedButtonColors(containerColor = if (selected) Gold.copy(alpha = 0.16f) else Color.Transparent),
        border = androidx.compose.foundation.BorderStroke(1.dp, if (selected) Gold else Color(0x22FFFFFF)),
        shape = RoundedCornerShape(10.dp),
    ) { Text(label, color = if (selected) GoldHi else TextDim, fontSize = 12.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center) }
}

@Composable
private fun StageRow(stage: Int) {
    val labels = listOf("۱ گفتار", "۲ ترجمه", "۳ صدا", "۴ خروجی")
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
        labels.forEachIndexed { i, label ->
            val done = stage > i || stage == 4
            val active = stage == i
            val color = when { done -> Success; active -> Gold; else -> TextMuted }
            Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.weight(1f)) {
                Box(
                    Modifier.size(30.dp).clip(RoundedCornerShape(15.dp))
                        .background(if (done || active) color.copy(alpha = 0.18f) else Bg)
                        .border(1.5.dp, color, RoundedCornerShape(15.dp)),
                    contentAlignment = Alignment.Center,
                ) { Text(if (done) "✓" else listOf("۱", "۲", "۳", "۴")[i], color = color, fontWeight = FontWeight.Black, fontSize = 13.sp) }
                Spacer(Modifier.height(4.dp))
                Text(label, color = if (done || active) TextMain else TextDim, fontSize = 10.sp, fontWeight = FontWeight.SemiBold)
            }
        }
    }
}
