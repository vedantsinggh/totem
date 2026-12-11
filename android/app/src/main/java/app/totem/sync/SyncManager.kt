package app.totem.sync

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import app.totem.data.Merge
import app.totem.data.Workspace
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import org.json.JSONArray
import org.json.JSONObject

sealed interface SyncStatus {
    data object Idle : SyncStatus
    data object Syncing : SyncStatus
    data class Synced(val at: Long, val laptop: String = "") : SyncStatus
    data class Offline(val message: String, val needsPenger: Boolean = false) : SyncStatus
}

/**
 * Keeps the phone and the laptop in step through Penger:
 *  - shortly after every edit (debounced), when the app opens, and when Penger
 *    says the laptop changed (LaptopChangedReceiver);
 *  - sends dirty documents in binder-sized batches, then pulls pages until the
 *    laptop says there is nothing more.
 */
class SyncManager private constructor(private val context: Context) {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val workspace = Workspace.get(context)
    private val bridge = PengerBridge(context)
    private val mutex = Mutex()
    private var debounce: Job? = null
    private val _status = MutableStateFlow<SyncStatus>(SyncStatus.Idle)
    val status: StateFlow<SyncStatus> = _status

    init {
        workspace.onEdited = { schedule(DEBOUNCE_MS) }
    }

    fun schedule(delayMs: Long = 0) {
        debounce?.cancel()
        debounce = scope.launch {
            delay(delayMs)
            syncNow()
        }
    }

    suspend fun syncNow() = mutex.withLock {
        _status.value = SyncStatus.Syncing
        _status.value = try {
            val dirty = workspace.dirtySnapshot()
            val sentVersions = dirty.associate { it.id to it.version }
            // 1) push local edits in binder-sized batches (one empty batch if nothing changed)
            var more = false
            for ((i, batch) in Merge.batches(dirty.map(Merge::outgoing), MAX_REQUEST_BYTES).ifEmpty { listOf(emptyList()) }.withIndex()) {
                val ids = batch.map { it.optString("id") }.toSet()
                more = exchange(batch, sentVersions.filterKeys { it in ids }, withProfile = i == 0)
            }
            // 2) pull the rest of the laptop's changes page by page
            var pages = 0
            while (more && pages++ < MAX_PAGES) more = exchange(emptyList(), emptyMap(), withProfile = false)
            val laptop = runCatching { bridge.status().second }.getOrDefault("")
            SyncStatus.Synced(System.currentTimeMillis(), laptop)
        } catch (e: BridgeException) {
            SyncStatus.Offline(e.message ?: "Can't reach the laptop", e.reason == BridgeException.Reason.NO_PENGER)
        } catch (e: Exception) {
            SyncStatus.Offline("Sync failed: ${e.message ?: e.javaClass.simpleName}")
        }
    }

    /** One request/answer round. Returns whether the laptop has more to send. */
    private suspend fun exchange(batch: List<JSONObject>, sent: Map<String, Long>, withProfile: Boolean): Boolean {
        val request = JSONObject()
            .put("version", 1)
            .put("since", workspace.cursor ?: JSONObject.NULL)
            .put("changes", JSONArray(batch))
            .put("max_bytes", MAX_RESPONSE_BYTES)
        if (withProfile) request.put("profile", workspace.profile.toJson())
        val response = bridge.sync(request)
        val docs = response.optJSONArray("changes")?.let { arr -> (0 until arr.length()).map { arr.getJSONObject(it) } }.orEmpty()
        workspace.applyResponse(sent, docs)
        response.optString("cursor").takeIf { it.isNotEmpty() && it != "null" }?.let { workspace.cursor = it }
        workspace.adoptProfile(response.optJSONObject("profile"))
        return response.optBoolean("more")
    }

    companion object {
        private const val DEBOUNCE_MS = 2_500L
        private const val MAX_REQUEST_BYTES = 350_000
        private const val MAX_RESPONSE_BYTES = 350_000
        private const val MAX_PAGES = 200

        @Volatile private var instance: SyncManager? = null
        fun get(context: Context): SyncManager = instance ?: synchronized(this) {
            instance ?: SyncManager(context.applicationContext).also { instance = it }
        }
    }
}

/** Penger tells us the laptop's TOTEM changed (only Penger holds the permission to send this). */
class LaptopChangedReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val pending = goAsync()
        val manager = SyncManager.get(context)
        CoroutineScope(Dispatchers.IO).launch {
            try { manager.syncNow() } finally { pending.finish() }
        }
    }
}
