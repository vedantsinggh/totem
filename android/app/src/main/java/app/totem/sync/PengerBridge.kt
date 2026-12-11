package app.totem.sync

import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.ServiceConnection
import android.content.pm.PackageManager
import android.os.Bundle
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.Message
import android.os.Messenger
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeout
import org.json.JSONObject
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/** Why a sync couldn't happen, phrased for people. */
class BridgeException(val reason: Reason, message: String) : Exception(message) {
    enum class Reason { NO_PENGER, NOT_PAIRED, UNREACHABLE, FAILED }
}

/**
 * Talks to Penger's TotemBridgeService over an Android Messenger. Penger owns the
 * paired, certificate-pinned connection to the laptop; TOTEM never sees its keys.
 * Binding is protected by a signature permission both apps declare.
 */
class PengerBridge(private val context: Context) {

    fun isPengerInstalled(): Boolean = try {
        context.packageManager.getPackageInfo(PENGER, 0)
        true
    } catch (_: PackageManager.NameNotFoundException) {
        false
    }

    suspend fun sync(request: JSONObject): JSONObject {
        val data = call(MSG_SYNC, Bundle().apply { putString("request", request.toString()) }, SYNC_TIMEOUT_MS)
        data.getString("error")?.let { error ->
            val reason = when {
                data.getBoolean("unreachable") -> BridgeException.Reason.UNREACHABLE
                error.contains("paired", ignoreCase = true) -> BridgeException.Reason.NOT_PAIRED
                else -> BridgeException.Reason.FAILED
            }
            throw BridgeException(reason, error)
        }
        val response = data.getString("response") ?: throw BridgeException(BridgeException.Reason.FAILED, "No answer from Penger")
        return JSONObject(response)
    }

    /** (paired, laptop name) */
    suspend fun status(): Pair<Boolean, String> {
        val data = call(MSG_STATUS, Bundle(), 5_000)
        return data.getBoolean("paired") to (data.getString("laptop") ?: "")
    }

    private suspend fun call(what: Int, payload: Bundle, timeoutMs: Long): Bundle = withTimeout(timeoutMs) {
        suspendCancellableCoroutine { cont ->
            val intent = Intent().setComponent(ComponentName(PENGER, SERVICE))
            lateinit var connection: ServiceConnection
            val replyHandler = Handler(Looper.getMainLooper()) { reply ->
                runCatching { context.unbindService(connection) }
                if (cont.isActive) cont.resume(Bundle(reply.data))
                true
            }
            connection = object : ServiceConnection {
                override fun onServiceConnected(name: ComponentName?, binder: IBinder?) {
                    val msg = Message.obtain(null, what).apply {
                        data = payload
                        replyTo = Messenger(replyHandler)
                    }
                    runCatching { Messenger(binder).send(msg) }.onFailure {
                        runCatching { context.unbindService(this) }
                        if (cont.isActive) cont.resumeWithException(BridgeException(BridgeException.Reason.FAILED, "Penger stopped"))
                    }
                }

                override fun onServiceDisconnected(name: ComponentName?) {
                    if (cont.isActive) cont.resumeWithException(BridgeException(BridgeException.Reason.FAILED, "Penger stopped"))
                }
            }
            val bound = runCatching { context.bindService(intent, connection, Context.BIND_AUTO_CREATE) }.getOrDefault(false)
            if (!bound) {
                cont.resumeWithException(BridgeException(BridgeException.Reason.NO_PENGER,
                    "Install Penger and pair it with your laptop to sync"))
                return@suspendCancellableCoroutine
            }
            cont.invokeOnCancellation { runCatching { context.unbindService(connection) } }
        }
    }

    companion object {
        const val PENGER = "app.penger"
        const val SERVICE = "app.penger.TotemBridgeService"
        private const val MSG_SYNC = 1
        private const val MSG_STATUS = 2
        private const val SYNC_TIMEOUT_MS = 120_000L
    }
}
