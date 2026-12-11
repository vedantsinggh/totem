package app.totem

import android.Manifest
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import app.totem.data.Workspace
import app.totem.sync.SyncManager
import app.totem.ui.TotemApp

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val prefs = getSharedPreferences("ui", MODE_PRIVATE)
        val workspace = Workspace.get(this)
        val sync = SyncManager.get(this)
        val timer = FocusTimer.get(this)
        if (Build.VERSION.SDK_INT >= 33) requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 1)
        setContent {
            var theme by remember { mutableStateOf(prefs.getString("theme", "system") ?: "system") }
            TotemApp(workspace, sync, timer, theme) {
                theme = it
                prefs.edit().putString("theme", it).apply()
            }
        }
    }

    override fun onResume() {
        super.onResume()
        SyncManager.get(this).schedule()  // catch up with the laptop whenever TOTEM comes to the front
        FocusTimer.get(this).tick()
    }
}
