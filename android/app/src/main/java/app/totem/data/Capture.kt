package app.totem.data

import java.time.DayOfWeek
import java.time.LocalDate

/**
 * Quick-capture syntax, identical to the desktop (totem.core.services.capture):
 *   #tag   !1..!4 / !low !med !high !urgent   @today @tomorrow @mon..@sun @2026-12-24
 *   and a trailing bare "today"/"tomorrow".
 */
data class ParsedCapture(val title: String, val dueDate: LocalDate? = null, val priority: Int = 0, val tags: List<String> = emptyList())

object Capture {
    private val PRIORITIES = mapOf(
        "1" to 1, "low" to 1, "2" to 2, "med" to 2, "medium" to 2,
        "3" to 3, "high" to 3, "4" to 4, "urgent" to 4,
    )
    private val WEEKDAYS = listOf("mon", "tue", "wed", "thu", "fri", "sat", "sun")

    private fun parseDate(raw: String, today: LocalDate): LocalDate? {
        val token = raw.lowercase()
        return when {
            token == "today" || token == "tod" -> today
            token in setOf("tomorrow", "tmr", "tom") -> today.plusDays(1)
            token.length >= 3 && token.take(3) in WEEKDAYS -> {
                val target = DayOfWeek.of(WEEKDAYS.indexOf(token.take(3)) + 1)
                var ahead = (target.value - today.dayOfWeek.value + 7) % 7
                if (ahead == 0) ahead = 7
                today.plusDays(ahead.toLong())
            }
            else -> runCatching { LocalDate.parse(token) }.getOrNull()
        }
    }

    fun parse(text: String, today: LocalDate = Clock.today()): ParsedCapture {
        val words = mutableListOf<String>()
        var due: LocalDate? = null
        var priority = 0
        val tags = mutableListOf<String>()
        for (token in text.split(Regex("\\s+")).filter { it.isNotEmpty() }) {
            when {
                token.startsWith("#") && token.length > 1 ->
                    if (tags.none { it.equals(token.drop(1), ignoreCase = true) }) tags += token.drop(1)
                token.startsWith("!") && token.drop(1).lowercase() in PRIORITIES -> priority = PRIORITIES.getValue(token.drop(1).lowercase())
                token.startsWith("@") && parseDate(token.drop(1), today) != null -> due = parseDate(token.drop(1), today)
                else -> words += token
            }
        }
        if (due == null && words.isNotEmpty() && words.last().lowercase() in setOf("today", "tomorrow")) {
            due = parseDate(words.removeAt(words.lastIndex), today)
        }
        return ParsedCapture(words.joinToString(" "), due, priority, tags)
    }
}
