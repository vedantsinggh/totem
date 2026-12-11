package app.totem

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import app.totem.data.Clock
import app.totem.data.FocusSession
import app.totem.data.Workspace
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

data class FocusState(
    val running: Boolean = false,
    val paused: Boolean = false,
    val totalSec: Int = 25 * 60,
    val endAtMs: Long = 0,          // while running
    val remainingAtPauseSec: Int = 0,
    val taskId: String? = null,
    val taskTitle: String = "",
) {
    val idle get() = !running && !paused
    fun remaining(now: Long = System.currentTimeMillis()): Int = when {
        running -> ((endAtMs - now) / 1000).toInt().coerceAtLeast(0)
        paused -> remainingAtPauseSec
        else -> totalSec
    }
    fun progress(now: Long = System.currentTimeMillis()) = if (totalSec == 0) 0f else 1f - remaining(now) / totalSec.toFloat()
}

/**
 * The phone's focus timer. Its state lives in preferences, so it survives the app
 * being closed; a notification with a live countdown shows while it runs. Finished
 * (or stopped after a minute) sessions are logged and sync to the laptop's streak.
 */
class FocusTimer private constructor(private val context: Context) {
    private val prefs = context.getSharedPreferences("focus", Context.MODE_PRIVATE)
    private val _state = MutableStateFlow(load())
    val state: StateFlow<FocusState> = _state

    fun setMinutes(minutes: Int) = update { if (it.idle) it.copy(totalSec = minutes * 60) else it }
    fun setTask(id: String?, title: String) = update { it.copy(taskId = id, taskTitle = title) }

    fun start() = update {
        val remaining = if (it.paused) it.remainingAtPauseSec else it.totalSec
        it.copy(running = true, paused = false, endAtMs = System.currentTimeMillis() + remaining * 1000L)
    }.also { notifyRunning() }

    fun pause() = update {
        if (!it.running) it else it.copy(running = false, paused = true, remainingAtPauseSec = it.remaining())
    }.also { cancelNotification() }

    fun toggle() = if (_state.value.running) pause() else start()

    fun stop() {
        val s = _state.value
        if (s.idle) return
        log(s.totalSec - s.remaining(), s, completed = false)
        reset()
    }

    /** Called on every UI tick: finishes the session once its time is up. Returns true when it just ended. */
    fun tick(): Boolean {
        val s = _state.value
        if (s.running && s.remaining() <= 0) {
            log(s.totalSec, s, completed = true)
            reset()
            notifyDone(s.totalSec / 60)
            return true
        }
        return false
    }

    private fun log(seconds: Int, s: FocusState, completed: Boolean) {
        if (seconds < 60) return
        Workspace.get(context).addFocus(FocusSession(Clock.newId(), Clock.nowIso(), seconds, s.totalSec, completed, s.taskId))
    }

    private fun reset() {
        update { FocusState(totalSec = it.totalSec, taskId = it.taskId, taskTitle = it.taskTitle) }
        cancelNotification()
    }

    private fun update(change: (FocusState) -> FocusState) {
        val next = change(_state.value)
        _state.value = next
        prefs.edit()
            .putBoolean("running", next.running).putBoolean("paused", next.paused)
            .putInt("total", next.totalSec).putLong("end", next.endAtMs)
            .putInt("left", next.remainingAtPauseSec).putString("task", next.taskId).putString("title", next.taskTitle)
            .apply()
    }

    private fun load() = FocusState(
        running = prefs.getBoolean("running", false), paused = prefs.getBoolean("paused", false),
        totalSec = prefs.getInt("total", 25 * 60), endAtMs = prefs.getLong("end", 0),
        remainingAtPauseSec = prefs.getInt("left", 0), taskId = prefs.getString("task", null),
        taskTitle = prefs.getString("title", "") ?: "",
    )

    // -- notifications -----------------------------------------------------------------------------
    private fun canNotify() = Build.VERSION.SDK_INT < 33 ||
        context.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED

    private fun manager() = context.getSystemService(NotificationManager::class.java)

    private fun channel(): String {
        manager().createNotificationChannel(NotificationChannel(CHANNEL, "Focus timer", NotificationManager.IMPORTANCE_LOW))
        manager().createNotificationChannel(NotificationChannel(CHANNEL_DONE, "Focus finished", NotificationManager.IMPORTANCE_HIGH))
        return CHANNEL
    }

    private fun openApp() = PendingIntent.getActivity(context, 0,
        Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE)

    private fun notifyRunning() {
        if (!canNotify()) return
        val s = _state.value
        val n = android.app.Notification.Builder(context, channel())
            .setSmallIcon(R.drawable.ic_stat_totem)
            .setContentTitle(if (s.taskTitle.isNotEmpty()) "Focusing on ${s.taskTitle}" else "Focusing")
            .setUsesChronometer(true).setChronometerCountDown(true).setWhen(s.endAtMs)
            .setOngoing(true).setOnlyAlertOnce(true).setContentIntent(openApp())
            .build()
        manager().notify(NOTIFY_ID, n)
    }

    private fun notifyDone(minutes: Int) {
        cancelNotification()
        if (!canNotify()) return
        channel()
        val n = android.app.Notification.Builder(context, CHANNEL_DONE)
            .setSmallIcon(R.drawable.ic_stat_totem)
            .setContentTitle("Focus session complete")
            .setContentText("$minutes minutes of focus. Nice work!")
            .setAutoCancel(true).setContentIntent(openApp())
            .build()
        manager().notify(NOTIFY_DONE_ID, n)
    }

    private fun cancelNotification() = manager().cancel(NOTIFY_ID)

    companion object {
        private const val CHANNEL = "focus"
        private const val CHANNEL_DONE = "focus-done"
        private const val NOTIFY_ID = 7
        private const val NOTIFY_DONE_ID = 8

        @Volatile private var instance: FocusTimer? = null
        fun get(context: Context) = instance ?: synchronized(this) {
            instance ?: FocusTimer(context.applicationContext).also { instance = it }
        }
    }
}
