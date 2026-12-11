package app.totem.data

import org.json.JSONObject

/** One stored document plus its sync bookkeeping. */
data class Local(
    val id: String,
    val type: String,          // "item" | "focus"
    val json: String,          // the document, exactly as last written
    val dirty: Boolean,        // changed here and not yet accepted by the laptop
    val base: String?,         // the laptop's updated_at this edit started from
    val version: Long,         // bumps on every local edit
)

/**
 * Applying the laptop's answer to what the phone holds. Pure (no Android) so it
 * is unit tested on the JVM.
 *
 * For every document the laptop returns:
 *  - nothing local, or local unchanged since we sent it -> take the laptop's version
 *  - edited again here while the request was in flight   -> keep ours, rebase on the laptop's stamp
 * Documents we sent that came back unmentioned were accepted as-is (or were a
 * create-then-delete the laptop never needed): mark them clean.
 */
object Merge {
    fun applyResponse(store: MutableMap<String, Local>, sentVersions: Map<String, Long>, docs: List<JSONObject>): Set<String> {
        val touched = mutableSetOf<String>()
        for (doc in docs) {
            val id = doc.optString("id").ifEmpty { continue }
            val type = doc.optString("type", "item")
            val local = store[id]
            val laptopStamp = doc.str("updated_at") ?: doc.str("started_at")
            val editedInFlight = local != null && local.dirty && sentVersions[id] != local.version
            store[id] = if (editedInFlight) {
                local!!.copy(base = laptopStamp)
            } else {
                Local(id, type, doc.toString(), dirty = false, base = laptopStamp, version = local?.version ?: 0)
            }
            touched += id
        }
        for ((id, version) in sentVersions) {
            if (id in touched) continue
            val local = store[id] ?: continue
            if (local.version == version) {
                val deleted = runCatching { !JSONObject(local.json).isNull("deleted_at") }.getOrDefault(false)
                if (deleted && local.base == null) store.remove(id) else store[id] = local.copy(dirty = false)
                touched += id
            }
        }
        return touched
    }

    /** The document to send for a dirty local entry: its JSON plus the base it was edited from. */
    fun outgoing(local: Local): JSONObject = JSONObject(local.json).put("base_updated_at", local.base ?: JSONObject.NULL)

    /** Split outgoing documents into requests under [maxBytes] each (Android's binder limit). */
    fun batches(docs: List<JSONObject>, maxBytes: Int): List<List<JSONObject>> {
        val out = mutableListOf<MutableList<JSONObject>>()
        var size = 0
        for (doc in docs) {
            val n = doc.toString().length
            if (out.isEmpty() || (size + n > maxBytes && out.last().isNotEmpty())) {
                out += mutableListOf<JSONObject>()
                size = 0
            }
            out.last() += doc
            size += n
        }
        return out
    }
}
