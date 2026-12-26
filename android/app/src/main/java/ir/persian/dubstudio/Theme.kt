package ir.persian.dubstudio

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

val Bg = Color(0xFF060C14)
val Panel = Color(0xFF101D2D)
val PanelHi = Color(0xFF16273B)
val Gold = Color(0xFFE3B65A)
val GoldHi = Color(0xFFF6D58A)
val Teal = Color(0xFF3DD6C4)
val TextMain = Color(0xFFF3F6FB)
val TextDim = Color(0xFFA8B6C9)
val TextMuted = Color(0xFF6E8098)
val Success = Color(0xFF3DDC97)
val Danger = Color(0xFFFF6470)

val StudioColors = darkColorScheme(
    primary = Gold,
    onPrimary = Color(0xFF1A1305),
    secondary = Teal,
    background = Bg,
    onBackground = TextMain,
    surface = Panel,
    onSurface = TextMain,
    surfaceVariant = PanelHi,
    onSurfaceVariant = TextDim,
    error = Danger,
)

@Composable
fun StudioTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = StudioColors, content = content)
}
