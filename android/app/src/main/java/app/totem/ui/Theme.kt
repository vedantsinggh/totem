package app.totem.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.ExperimentalTextApi
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import app.totem.R

/** TOTEM's tokens: identical values to the desktop's Paper and Ink palettes. */
@Immutable
data class Tokens(
    val dark: Boolean,
    val bg: Color, val surface: Color, val hover: Color, val active: Color,
    val border: Color, val borderStrong: Color,
    val text: Color, val text2: Color, val text3: Color,
    val accent: Color, val accentMuted: Color,
    val gold: Color, val goldMuted: Color,
    val ink: Color, val onInk: Color,
    val danger: Color, val warning: Color,
    val doodleInk: Color, val doodlePaper: Color, val leaf: Color, val cheek: Color,
)

val Paper = Tokens(
    dark = false,
    bg = Color(0xFFF7F5F0), surface = Color(0xFFFFFFFF), hover = Color(0xFFEEEBE3), active = Color(0xFFE6E2D8),
    border = Color(0xFFE6E2D8), borderStrong = Color(0xFFD2CDC0),
    text = Color(0xFF171614), text2 = Color(0xFF5E5A52), text3 = Color(0xFF8F8A7F),
    accent = Color(0xFF1E9E68), accentMuted = Color(0xFFE1F2E8),
    gold = Color(0xFFF2C14E), goldMuted = Color(0xFFFBF0CF),
    ink = Color(0xFF171614), onInk = Color(0xFFFFFFFF),
    danger = Color(0xFFD7473A), warning = Color(0xFFBE8410),
    doodleInk = Color(0xFF171614), doodlePaper = Color(0xFFFFFFFF), leaf = Color(0xFF1E9E68), cheek = Color(0xFFF6B3A0),
)

val Ink = Tokens(
    dark = true,
    bg = Color(0xFF151412), surface = Color(0xFF1E1D1A), hover = Color(0xFF272622), active = Color(0xFF302E29),
    border = Color(0xFF2C2A26), borderStrong = Color(0xFF3C3A34),
    text = Color(0xFFEFECE4), text2 = Color(0xFFABA69B), text3 = Color(0xFF7A766C),
    accent = Color(0xFF45C88F), accentMuted = Color(0xFF1A2D23),
    gold = Color(0xFFF2C14E), goldMuted = Color(0xFF3A3120),
    ink = Color(0xFFEFECE4), onInk = Color(0xFF151412),
    danger = Color(0xFFEF6B5B), warning = Color(0xFFE8B44C),
    doodleInk = Color(0xFFEFECE4), doodlePaper = Color(0xFF26251F), leaf = Color(0xFF45C88F), cheek = Color(0xFFC77D6B),
)

/** Note card colors; same in both themes (they carry dark ink text). */
val NoteColors = linkedMapOf(
    "sun" to Color(0xFFFFCB6B), "coral" to Color(0xFFFF9B76), "lilac" to Color(0xFFB89CF7),
    "lime" to Color(0xFFDDEB8A), "sky" to Color(0xFF9ED2F7), "mint" to Color(0xFFA6E3C4),
)
val NoteInk = Color(0xFF1B1A17)

/** Same stable pick as the desktop's note_color(): first 8 hex chars of the id. */
fun noteColor(key: String?, id: String): Color {
    NoteColors[key]?.let { return it }
    val n = id.take(8).toLongOrNull(16) ?: 0L
    return NoteColors.values.toList()[(n % NoteColors.size).toInt()]
}

val PriorityColors = mapOf(1 to Color(0xFF6B9BEF), 2 to Color(0xFFD9A33A), 3 to Color(0xFFE8813A), 4 to Color(0xFFE5534B))

@OptIn(ExperimentalTextApi::class)
private fun bricolage(weight: Int) = Font(
    R.font.bricolage, FontWeight(weight),
    variationSettings = FontVariation.Settings(FontVariation.weight(weight)),
)

@OptIn(ExperimentalTextApi::class)
val Display = FontFamily(bricolage(500), bricolage(600), bricolage(700), bricolage(800))

@OptIn(ExperimentalTextApi::class)
val Hand = FontFamily(Font(R.font.caveat, FontWeight.Medium, variationSettings = FontVariation.Settings(FontVariation.weight(500))))

object Type {
    val hero = TextStyle(fontFamily = Display, fontWeight = FontWeight.Bold, fontSize = 34.sp, lineHeight = 38.sp, letterSpacing = (-0.6).sp)
    val display = TextStyle(fontFamily = Display, fontWeight = FontWeight.Bold, fontSize = 42.sp, lineHeight = 46.sp, letterSpacing = (-1).sp)
    val title = TextStyle(fontFamily = Display, fontWeight = FontWeight.Bold, fontSize = 20.sp, lineHeight = 24.sp)
    val card = TextStyle(fontFamily = Display, fontWeight = FontWeight.SemiBold, fontSize = 18.sp, lineHeight = 22.sp)
    val timer = TextStyle(fontFamily = Display, fontWeight = FontWeight.Bold, fontSize = 58.sp, letterSpacing = (-1).sp)
    val hand = TextStyle(fontFamily = Hand, fontSize = 22.sp, lineHeight = 24.sp)
    val body = TextStyle(fontSize = 15.sp, lineHeight = 21.sp)
    val small = TextStyle(fontSize = 13.sp, lineHeight = 17.sp)
    val tiny = TextStyle(fontSize = 11.sp, fontWeight = FontWeight.SemiBold, letterSpacing = 0.6.sp)
}

val LocalTokens = staticCompositionLocalOf { Paper }

/** "system" follows the phone, or force "light" (Paper) / "dark" (Ink). */
@Composable
fun TotemTheme(mode: String = "system", content: @Composable () -> Unit) {
    val dark = when (mode) { "dark" -> true; "light" -> false; else -> isSystemInDarkTheme() }
    val t = if (dark) Ink else Paper
    val scheme = if (dark) {
        darkColorScheme(primary = t.ink, onPrimary = t.onInk, background = t.bg, surface = t.surface,
            onBackground = t.text, onSurface = t.text, secondary = t.accent, surfaceVariant = t.hover,
            outline = t.borderStrong, error = t.danger)
    } else {
        lightColorScheme(primary = t.ink, onPrimary = t.onInk, background = t.bg, surface = t.surface,
            onBackground = t.text, onSurface = t.text, secondary = t.accent, surfaceVariant = t.hover,
            outline = t.borderStrong, error = t.danger)
    }
    CompositionLocalProvider(LocalTokens provides t) {
        MaterialTheme(colorScheme = scheme, content = content)
    }
}
