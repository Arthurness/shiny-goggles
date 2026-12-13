package com.example.deskpal

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.provider.Settings
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import android.widget.EditText
import android.widget.ImageButton
import android.widget.LinearLayout
import android.widget.TextView
import com.example.deskpal.ai.ChatMessage
import com.example.deskpal.ai.LlmBackend
import com.example.deskpal.character.CharState
import com.example.deskpal.character.IdleBehavior
import com.example.deskpal.character.PlaceholderCharacterView
import com.example.deskpal.voice.VoiceIO
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlin.math.hypot
import kotlin.math.max

class OverlayService : Service(), IdleBehavior.Host {

    companion object {
        const val ACTION_STOP = "com.example.deskpal.STOP"
        private const val CHANNEL = "deskpal"
        private const val NOTIF_ID = 1
        @Volatile var running = false
    }

    private val handler = Handler(Looper.getMainLooper())
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)

    private lateinit var wm: WindowManager
    private lateinit var params: WindowManager.LayoutParams
    private lateinit var root: LinearLayout
    private lateinit var bubble: TextView
    private lateinit var inputRow: LinearLayout
    private lateinit var input: EditText
    private lateinit var character: PlaceholderCharacterView   // swap for a Live2D CharacterView
    private lateinit var voice: VoiceIO
    private lateinit var idle: IdleBehavior
    private lateinit var settings: AppSettings
    private lateinit var backend: LlmBackend

    private val history = mutableListOf<ChatMessage>()
    private var chatOpen = false
    private var busy = false
    private val hideBubble = Runnable { bubble.visibility = View.GONE }

    private val dm get() = resources.displayMetrics
    private fun dp(v: Int) = (v * dm.density).toInt()

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_STOP) { stopSelf(); return START_NOT_STICKY }
        postForeground()                       // must happen promptly after startForegroundService
        if (!Settings.canDrawOverlays(this)) { stopSelf(); return START_NOT_STICKY }
        if (!running) { buildOverlay(); running = true }
        return START_STICKY
    }

    // ---------- foreground notification ----------

    private fun postForeground() {
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(
            NotificationChannel(CHANNEL, "Companion", NotificationManager.IMPORTANCE_MIN)
        )
        val stop = PendingIntent.getService(
            this, 0, Intent(this, OverlayService::class.java).setAction(ACTION_STOP),
            PendingIntent.FLAG_IMMUTABLE
        )
        val n = Notification.Builder(this, CHANNEL)
            .setSmallIcon(android.R.drawable.ic_dialog_info)
            .setContentTitle("Your companion is on screen")
            .addAction(Notification.Action.Builder(null, "Dismiss", stop).build())
            .build()
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(NOTIF_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        } else {
            startForeground(NOTIF_ID, n)
        }
    }

    // ---------- overlay UI ----------

    private fun buildOverlay() {
        settings = AppSettings(this)
        backend = settings.createBackend()
        wm = getSystemService(WINDOW_SERVICE) as WindowManager

        character = PlaceholderCharacterView(this)
        voice = VoiceIO(this) { character.setMouthOpen(it) }

        bubble = TextView(this).apply {
            visibility = View.GONE
            setTextColor(Color.BLACK)
            textSize = 14f
            maxWidth = dp(230)
            setPadding(dp(12), dp(8), dp(12), dp(8))
            background = GradientDrawable().apply {
                setColor(Color.WHITE); cornerRadius = dp(14).toFloat(); setStroke(dp(1), 0xFFCCCCCC.toInt())
            }
        }

        input = EditText(this).apply {
            hint = "Say something…"
            setTextColor(Color.BLACK); setHintTextColor(Color.GRAY)
            maxLines = 3
            imeOptions = EditorInfo.IME_ACTION_SEND
            setSingleLine()
            setOnEditorActionListener { _, action, _ ->
                if (action == EditorInfo.IME_ACTION_SEND) { send(text.toString()); true } else false
            }
        }
        val mic = ImageButton(this).apply {
            setImageResource(android.R.drawable.ic_btn_speak_now)
            setBackgroundColor(Color.TRANSPARENT)
            setOnClickListener { startListening() }
        }
        inputRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            visibility = View.GONE
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(10), dp(2), dp(4), dp(2))
            background = GradientDrawable().apply { setColor(Color.WHITE); cornerRadius = dp(20).toFloat() }
            addView(input, LinearLayout.LayoutParams(dp(180), LinearLayout.LayoutParams.WRAP_CONTENT))
            addView(mic, LinearLayout.LayoutParams(dp(40), dp(40)))
        }

        // Order matters: the character is last so it stays put when the bubble/input grow upward.
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            addView(bubble)
            addView(inputRow)
            addView(character, LinearLayout.LayoutParams(dp(140), dp(170)))
        }

        params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.BOTTOM or Gravity.START
            x = dp(20); y = dp(80)
            softInputMode = WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE
        }

        idle = IdleBehavior(this)
        character.setOnTouchListener(touchListener())
        wm.addView(root, params)
        idle.start()
    }

    private fun touchListener() = object : View.OnTouchListener {
        var downX = 0f; var downY = 0f; var startX = 0; var startY = 0; var dragging = false

        override fun onTouch(v: View, e: MotionEvent): Boolean {
            when (e.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    downX = e.rawX; downY = e.rawY; startX = params.x; startY = params.y
                    dragging = false
                    idle.paused = true; idle.poke()
                }
                MotionEvent.ACTION_MOVE -> {
                    val dx = e.rawX - downX; val dy = e.rawY - downY
                    if (!dragging && hypot(dx, dy) > dp(8)) { dragging = true; character.setState(CharState.SURPRISED) }
                    if (dragging) {
                        params.x = (startX + dx).toInt().coerceIn(0, max(0, dm.widthPixels - root.width))
                        params.y = (startY - dy).toInt().coerceIn(0, max(0, dm.heightPixels - root.height))
                        wm.updateViewLayout(root, params)
                    }
                }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    val wasTap = !dragging && e.actionMasked == MotionEvent.ACTION_UP
                    idle.poke()
                    if (wasTap) toggleChat() else idle.paused = chatOpen || busy
                }
            }
            return true
        }
    }

    override fun walk(dxPx: Int): Boolean {
        val nx = params.x + dxPx
        if (nx < 0 || nx > max(0, dm.widthPixels - root.width)) return false
        params.x = nx
        wm.updateViewLayout(root, params)
        return true
    }

    override fun setState(state: CharState) = character.setState(state)
    override fun setFacingLeft(left: Boolean) = character.setFacingLeft(left)

    // ---------- chat ----------

    private fun toggleChat() {
        chatOpen = !chatOpen
        inputRow.visibility = if (chatOpen) View.VISIBLE else View.GONE
        params.flags = if (chatOpen) {
            params.flags and WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE.inv()
        } else {
            params.flags or WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
        }
        wm.updateViewLayout(root, params)
        idle.paused = chatOpen || busy

        val imm = getSystemService(InputMethodManager::class.java)
        if (chatOpen) {
            input.requestFocus()
            handler.postDelayed({ imm.showSoftInput(input, InputMethodManager.SHOW_IMPLICIT) }, 150)
            if (history.isEmpty()) showBubble("Hi! I'm ${settings.name}. Type or tap the mic.", 5_000)
        } else {
            imm.hideSoftInputFromWindow(input.windowToken, 0)
        }
    }

    private fun showBubble(text: String, hideAfterMs: Long = 0) {
        handler.removeCallbacks(hideBubble)
        bubble.text = text
        bubble.visibility = View.VISIBLE
        if (hideAfterMs > 0) handler.postDelayed(hideBubble, hideAfterMs)
    }

    private fun startListening() {
        if (checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            showBubble("I need microphone permission. Open the DeskPal app to grant it.", 5_000)
            return
        }
        idle.paused = true
        showBubble("Listening…")
        voice.listen(
            onResult = { send(it) },
            onFail = { showBubble(it, 4_000); idle.paused = chatOpen }
        )
    }

    private fun send(raw: String) {
        val text = raw.trim()
        if (text.isEmpty() || busy) return
        input.setText("")
        history += ChatMessage(true, text)
        busy = true
        idle.paused = true
        showBubble("…")

        scope.launch {
            val reply = try {
                backend.reply(settings.systemPrompt(), history.toList())
            } catch (e: Exception) {
                history.removeAt(history.lastIndex)       // keep roles alternating
                busy = false
                idle.paused = chatOpen
                character.setState(CharState.SAD)
                showBubble((e.message ?: e.javaClass.simpleName).take(140), 6_000)
                return@launch
            }
            val (emotion, line) = Persona.parse(reply)
            history += ChatMessage(false, line)
            busy = false
            character.setState(emotion)
            showBubble(line)
            voice.speak(line) {
                character.setState(CharState.STAND)
                idle.paused = chatOpen
                showBubble(line, 6_000)
            }
        }
    }

    override fun onDestroy() {
        scope.cancel()
        if (::idle.isInitialized) idle.stop()
        if (::voice.isInitialized) voice.shutdown()
        if (::root.isInitialized) runCatching { wm.removeView(root) }
        running = false
        super.onDestroy()
    }
}
