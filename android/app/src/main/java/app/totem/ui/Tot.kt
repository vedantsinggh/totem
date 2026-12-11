package app.totem.ui

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

enum class Mood { CALM, HAPPY, SLEEPY, FOCUSED, PROUD, CURIOUS, WAVE }

private fun p(d: String): Path = PathParser().parsePathString(d).toPath()

/** Tot's geometry, shared with the desktop (src/totem/ui/doodles/mascot.py), on a 120x150 grid. */
private object Geo {
    val head = p("M33 44 C32 30 44 23 60 23 C77 23 88 30 88 45 L88.5 68 C89 83 78 91 60 91 C42 91 31 84 32 69 Z")
    val stem = p("M61 23 C60.5 17 62 12 66 8")
    val leafR = p("M66 9 C70 2 81 1 86 3 C83 11 74 15 66 9 Z")
    val leafL = p("M61.5 16 C57 10 49 9 45 11 C48 17 56 19 61.5 16 Z")
    val body = p("M36 150 L41 103 C42 95 49 91 60 91 C71 91 78 95 79 103 L84 150")
    val collar = p("M50 93 L60 104 L70 93")
    val gem = p("M60 112 L66.5 120 L60 128.5 L53.5 120 Z")
    val armsDown = listOf(p("M41.5 107 C34 111 28 117 26 124"), p("M78.5 107 C86 111 92 117 94 124"))
    val armsUp = listOf(p("M42 106 C33 99 28 88 27 78"), p("M78 106 C87 99 92 88 93 78"))
    val armWave = listOf(p("M41.5 107 C34 111 28 117 26 124"), p("M78 106 C88 101 94 92 97 82"))
    val happyEyes = listOf(p("M45 60 Q50 52 55 60"), p("M66 60 Q71 52 76 60"))
    val bigSmile = p("M53.5 69 Q60.5 80 67.5 69 Z")
    val smile = p("M56 71 Q60.5 75 65 71")
    val sleepyEyes = listOf(p("M45 59 Q50 63 55 59"), p("M66 59 Q71 63 76 59"))
    val zz = listOf(p("M92 26 L100 26 L92 34 L100 34"), p("M103 12 L109 12 L103 18 L109 18"))
    val brows = listOf(p("M44 49 L55 52"), p("M77 49 L66 52"))
    val flat = p("M56 72 L65 72")
    val curiousBrow = p("M66 46 Q71 43 76 46")
    val waveSmile = p("M54 70 Q60.5 77 67 70")

    fun spark(x: Float, y: Float, s: Float) = p(
        "M$x ${y - s} Q${x + s * .18f} ${y - s * .18f} ${x + s} $y Q${x + s * .18f} ${y + s * .18f} $x ${y + s} " +
            "Q${x - s * .18f} ${y + s * .18f} ${x - s} $y Q${x - s * .18f} ${y - s * .18f} $x ${y - s} Z")
}

/**
 * Tot, TOTEM's mascot. [body] false draws only the head (for small spots).
 * Tapping makes Tot hop, and [onTap] runs.
 */
@Composable
fun Tot(mood: Mood, size: Dp, modifier: Modifier = Modifier, body: Boolean = true, onTap: (() -> Unit)? = null) {
    val t = LocalTokens.current
    val hop = remember { Animatable(0f) }
    val scope = rememberCoroutineScope()
    LaunchedEffect(mood) {
        hop.snapTo(0f)
        hop.animateTo(1f, tween(520, easing = FastOutSlowInEasing))
    }
    val width = if (body) size * (120f / 150f) else size * (100f / 96f)
    val tap = if (onTap != null) Modifier.clickable(remember { MutableInteractionSource() }, null) {
        scope.launch { hop.snapTo(0f); hop.animateTo(1f, tween(520, easing = FastOutSlowInEasing)) }
        onTap()
    } else Modifier
    Canvas(modifier.size(width, size).then(tap)) {
        val lift = -6.dp.toPx() * 4 * hop.value * (1 - hop.value)
        val (vx, vy, vw, vh) = if (body) listOf(0f, 0f, 120f, 150f) else listOf(12f, 0f, 100f, 96f)
        val scale = minOf(this.size.width / vw, this.size.height / vh)
        translate(top = lift) {
            withTransform({
                translate(-vx * scale, -vy * scale)
                scale(scale, scale, pivot = Offset.Zero)
            }) { drawTot(mood, body, t, 1f) }
        }
    }
}

private fun DrawScope.drawTot(mood: Mood, body: Boolean, t: Tokens, unit: Float) {
    val ink = t.doodleInk
    fun stroke(w: Float = 5f) = Stroke(width = w * unit, cap = StrokeCap.Round, join = StrokeJoin.Round)
    fun shape(path: Path, fill: Color?, w: Float = 5f) {
        fill?.let { drawPath(path, it) }
        drawPath(path, ink, style = stroke(w))
    }
    fun line(path: Path, w: Float = 5f) = drawPath(path, ink, style = stroke(w))

    if (body) {
        shape(Geo.body, t.doodlePaper)
        line(Geo.collar)
        val arms = when (mood) { Mood.PROUD -> Geo.armsUp; Mood.WAVE -> Geo.armWave; else -> Geo.armsDown }
        arms.forEach { line(it) }
        shape(Geo.gem, t.leaf, 3.5f)
    }
    shape(Geo.head, t.doodlePaper)
    line(Geo.stem)
    shape(Geo.leafR, t.leaf)
    shape(Geo.leafL, t.leaf)
    drawOval(t.cheek, Offset(38f, 66.8f), Size(11f, 6.4f))
    drawOval(t.cheek, Offset(72f, 66.8f), Size(11f, 6.4f))

    when (mood) {
        Mood.CALM -> { dot(50f, 58f, 4.2f, ink); dot(71f, 58f, 4.2f, ink); line(Geo.smile, 3.5f) }
        Mood.HAPPY, Mood.PROUD -> {
            Geo.happyEyes.forEach { line(it, 4f) }
            shape(Geo.bigSmile, ink, 3f)
        }
        Mood.SLEEPY -> {
            Geo.sleepyEyes.forEach { line(it, 3.5f) }
            drawOval(ink, Offset(57.5f, 69.4f), Size(6f, 7.2f))
            Geo.zz.forEachIndexed { i, z -> line(z, if (i == 0) 3f else 2.6f) }
        }
        Mood.FOCUSED -> {
            Geo.brows.forEach { line(it, 3.5f) }
            dot(50f, 59f, 3.6f, ink); dot(71f, 59f, 3.6f, ink); line(Geo.flat, 3.5f)
        }
        Mood.CURIOUS -> {
            dot(50f, 58f, 3.6f, ink); dot(71f, 57f, 5.4f, ink); dot(72.6f, 55.4f, 1.5f, t.doodlePaper)
            line(Geo.curiousBrow, 3f)
            drawCircle(ink, 3.2f, Offset(60.5f, 73f), style = stroke(3f))
        }
        Mood.WAVE -> { dot(50f, 58f, 4.2f, ink); line(Geo.happyEyes[1], 4f); line(Geo.waveSmile, 3.5f) }
    }
    val sparks = when (mood) {
        Mood.PROUD -> listOf(Triple(16f, 60f, 7f), Triple(104f, 56f, 6f), Triple(98f, 30f, 4f))
        Mood.HAPPY -> listOf(Triple(102f, 40f, 5f))
        else -> emptyList()
    }
    sparks.forEach { (x, y, s) -> shape(Geo.spark(x, y, s), t.gold, 2.5f) }
}

private fun DrawScope.dot(x: Float, y: Float, r: Float, color: Color) = drawCircle(color, r, Offset(x, y))
