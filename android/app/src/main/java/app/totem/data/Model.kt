package app.totem.data

import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.ZoneId
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import java.util.UUID

/**
 * The phone's copy of TOTEM data, in the same JSON "document" shape as the
 * desktop's totem.sync.docs (see that module for the contract). Unknown fields
 * in [properties] are kept as-is so nothing the laptop stores is lost here.
 */
data class TaskInfo(
    val status: String = "todo",
    val priority: Int = 0,
    val dueDate: String? = null,
    val completedAt: String? = null,
    val projectId: String? = null,
) {
    val isDone get() = status == "done"
    val isOpen get() = status == "todo" || status == "in_progress"
    val due: LocalDate? get() = dueDate?.let { runCatching { LocalDate.parse(it) }.getOrNull() }
}

data class ProjectInfo(val status: String = "active", val startDate: String? = null, val dueDate: String? = null)

data class Item(
    val id: String,
    val kind: String,
    val title: String = "",
    val content: String = "",
    val parentId: String? = null,
    val pinned: Boolean = false,
    val favorite: Boolean = false,
    val icon: String? = null,
    val properties: String = "{}",
    val tags: List<String> = emptyList(),
    val createdAt: String = Clock.nowIso(),
    val updatedAt: String = Clock.nowIso(),
    val deletedAt: String? = null,
    val task: TaskInfo? = null,
    val project: ProjectInfo? = null,
    val journalDate: String? = null,
) {
    val isDeleted get() = deletedAt != null
    val displayTitle get() = title.trim().ifEmpty { "Untitled" }
    val color: String? get() = runCatching { JSONObject(properties).optString("color").ifEmpty { null } }.getOrNull()

    fun withProperty(key: String, value: Any?): Item {
        val props = runCatching { JSONObject(properties) }.getOrDefault(JSONObject())
        if (value == null) props.remove(key) else props.put(key, value)
        return copy(properties = props.toString())
    }

    fun toJson(): JSONObject = JSONObject().apply {
        put("type", "item")
        put("id", id)
        put("kind", kind)
        put("title", title)
        put("content", content)
        put("parent_id", parentId ?: JSONObject.NULL)
        put("pinned", pinned)
        put("favorite", favorite)
        put("icon", icon ?: JSONObject.NULL)
        put("properties", runCatching { JSONObject(properties) }.getOrDefault(JSONObject()))
        put("tags", JSONArray(tags))
        put("created_at", createdAt)
        put("updated_at", updatedAt)
        put("deleted_at", deletedAt ?: JSONObject.NULL)
        task?.let {
            put("task", JSONObject()
                .put("status", it.status).put("priority", it.priority)
                .put("due_date", it.dueDate ?: JSONObject.NULL)
                .put("completed_at", it.completedAt ?: JSONObject.NULL)
                .put("project_id", it.projectId ?: JSONObject.NULL))
        }
        project?.let {
            put("project", JSONObject().put("status", it.status)
                .put("start_date", it.startDate ?: JSONObject.NULL).put("due_date", it.dueDate ?: JSONObject.NULL))
        }
        journalDate?.let { put("journal", JSONObject().put("entry_date", it)) }
    }

    companion object {
        fun fromJson(o: JSONObject): Item? {
            val id = o.optString("id")
            val kind = o.optString("kind")
            if (id.isEmpty() || kind.isEmpty()) return null
            val task = o.optJSONObject("task")?.let {
                TaskInfo(it.optString("status", "todo"), it.optInt("priority", 0), it.str("due_date"),
                    it.str("completed_at"), it.str("project_id"))
            }
            val project = o.optJSONObject("project")?.let {
                ProjectInfo(it.optString("status", "active"), it.str("start_date"), it.str("due_date"))
            }
            val tags = o.optJSONArray("tags")?.let { arr -> (0 until arr.length()).map { arr.optString(it) } } ?: emptyList()
            return Item(
                id = id, kind = kind, title = o.optString("title"), content = o.optString("content"),
                parentId = o.str("parent_id"), pinned = o.optBoolean("pinned"), favorite = o.optBoolean("favorite"),
                icon = o.str("icon"), properties = (o.optJSONObject("properties") ?: JSONObject()).toString(),
                tags = tags, createdAt = o.str("created_at") ?: Clock.nowIso(),
                updatedAt = o.str("updated_at") ?: Clock.nowIso(), deletedAt = o.str("deleted_at"),
                task = task, project = project, journalDate = o.optJSONObject("journal")?.str("entry_date"),
            )
        }
    }
}

data class FocusSession(
    val id: String,
    val startedAt: String,
    val seconds: Int,
    val plannedSeconds: Int,
    val completed: Boolean,
    val taskId: String?,
) {
    fun toJson(): JSONObject = JSONObject().put("type", "focus").put("id", id).put("started_at", startedAt)
        .put("seconds", seconds).put("planned_seconds", plannedSeconds).put("completed", completed)
        .put("task_id", taskId ?: JSONObject.NULL)

    companion object {
        fun fromJson(o: JSONObject): FocusSession? {
            val id = o.optString("id").ifEmpty { return null }
            return FocusSession(id, o.str("started_at") ?: Clock.nowIso(), o.optInt("seconds"),
                o.optInt("planned_seconds"), o.optBoolean("completed"), o.str("task_id"))
        }
    }
}

data class Profile(val name: String = "", val avatar: String = "{}", val updatedAt: String? = null) {
    fun toJson(): JSONObject = JSONObject().put("type", "profile").put("name", name)
        .put("avatar", runCatching { JSONObject(avatar) }.getOrDefault(JSONObject()))
        .put("updated_at", updatedAt ?: JSONObject.NULL)
}

/** JSONObject.optString returns "null" for JSON null; this returns null. */
fun JSONObject.str(key: String): String? = if (isNull(key)) null else optString(key).ifEmpty { null }

object Clock {
    /** UTC, microsecond precision, no zone suffix: exactly what TOTEM's Python side writes. */
    private val ISO = DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss.SSSSSS")

    var override: (() -> LocalDateTime)? = null  // tests

    fun nowUtc(): LocalDateTime = override?.invoke() ?: LocalDateTime.now(ZoneOffset.UTC)
    fun nowIso(): String = nowUtc().format(ISO)
    fun today(): LocalDate = LocalDate.now()

    fun parse(iso: String?): LocalDateTime? = iso?.let {
        runCatching { LocalDateTime.parse(it.removeSuffix("Z").take(26)) }.getOrNull()
    }

    /** Local calendar day of a stored UTC timestamp. */
    fun localDay(iso: String?): LocalDate? = parse(iso)?.atOffset(ZoneOffset.UTC)
        ?.atZoneSameInstant(ZoneId.systemDefault())?.toLocalDate()

    fun newId(): String = UUID.randomUUID().toString().replace("-", "")
}
