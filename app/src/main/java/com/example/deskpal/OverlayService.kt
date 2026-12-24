package com.example.deskpal

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.provider.Settings
import android.text.InputType
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import android.widget.Button
import android.widget.EditText
import android.widget.ImageButton
import android.widget.LinearLayout
import android.widget.TextView
import com.example.deskpal.actions.CommandParser
import com.example.deskpal.actions.DeviceActions
import com.example.deskpal.actions.PalAccessibilityService
import com.example.deskpal.ai.ChatMessage
import com.example.deskpal.ai.LlmBackend
import com.example.deskpal.character.AnimMapping
import com.example.deskpal.character.CharState
import com.example.deskpal.character.CharacterView
import com.example.deskpal.character.ModelCharacterView
import com.example.deskpal.character.IdleBehavior
import com.example.deskpal.character.PlaceholderCharacterView
import com.example.deskpal.voice.VoiceIO
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineExceptionHandler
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
    private val scope = CoroutineScope(
        SupervisorJob() + Dispatchers.Main + CoroutineExceptionHandler { _, e ->
            CrashLog.record(this, e)
            busy = false
            if (::idle.isInitialized) idle.paused = chatOpen
            if (::bubbleScroll.isInitialized) {
                showBubble("Something went wrong: ${e.javaClass.simpleName}: ${e.message}".take(200), 10_000)
            }
        }
    )

    private lateinit var wm: WindowManager
    private lateinit var params: WindowManager.LayoutParams
    private lateinit var root: LinearLayout
    private lateinit var bubble: TextView
    private lateinit var bubbleScroll: MaxHeightScrollView
    private lateinit var confirmRow: LinearLayout
    private lateinit var confirmText: TextView
    private lateinit var inputRow: LinearLayout
    private lateinit var input: EditText
    private lateinit var character: CharacterView
    private var startupNote: String? = null
    private lateinit var voice: VoiceIO
    private lateinit var idle: IdleBehavior
    private lateinit var settings: AppSettings
    private lateinit var backend: LlmBackend

    private val history = mutableListOf<ChatMessage>()
    private var chatOpen = false
    private var busy = false
    private var pending: (() -> Unit)? = null
    private val hideBubble = Runnable { bubbleScroll.visibility = View.GONE }
    private val confirmTimeout = Runnable { cancelPending("Okay, never mind.") }

    private val dm get() = resources.displayMetrics
    private fun dp(v: Int) = (v * dm.density).toInt()

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        CrashLog.install(this)
    }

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

    private fun rounded(color: Int, radiusDp: Int) = GradientDrawable().apply {
        setColor(color); cornerRadius = dp(radiusDp).toFloat(); setStroke(dp(1), 0xFFCCCCCC.toInt())
    }

    private fun buildOverlay() {
        settings = AppSettings(this)
        backend = settings.createBackend()
        wm = getSystemService(WINDOW_SERVICE) as WindowManager
        history.addAll(settings.loadHistory())

        character = createCharacter()
        voice = VoiceIO(this) { character.setMouthOpen(it) }
        voice.configure(settings.gender, settings.pitch, settings.rate)

        bubble = TextView(this).apply {
            setTextColor(Color.BLACK)
            textSize = 14f
            maxWidth = dp(260)
            setPadding(dp(12), dp(8), dp(12), dp(8))
            background = rounded(Color.WHITE, 14)
        }

        bubbleScroll = MaxHeightScrollView(this, (dm.heightPixels * 0.35f).toInt()).apply {
            visibility = View.GONE
            isVerticalScrollBarEnabled = true
            addView(bubble)
        }

        confirmText = TextView(this).apply { setTextColor(Color.BLACK); textSize = 13f; maxWidth = dp(220) }
        val yes = Button(this).apply {
            text = "Yes"
            setOnClickListener { val p = pending; clearPending(); p?.invoke() }
        }
        val no = Button(this).apply { text = "No"; setOnClickListener { cancelPending("Okay, cancelled.") } }
        confirmRow = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
            setPadding(dp(12), dp(8), dp(12), dp(4))
            background = rounded(Color.WHITE, 14)
            addView(confirmText)
            addView(LinearLayout(context).apply {
                orientation = LinearLayout.HORIZONTAL
                addView(yes); addView(no)
            })
        }

        input = EditText(this).apply {
            hint = "Say something…"
            setTextColor(Color.BLACK); setHintTextColor(Color.GRAY)
            // Wraps onto several lines (up to 5, then scrolls) instead of running off the side.
            setRawInputType(InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_SENTENCES)
            setHorizontallyScrolling(false)
            maxLines = 5
            isVerticalScrollBarEnabled = true
            imeOptions = EditorInfo.IME_ACTION_SEND
            setOnEditorActionListener { _, action, _ ->
                if (action == EditorInfo.IME_ACTION_SEND) { send(text.toString()); true } else false
            }
        }
        val mic = ImageButton(this).apply {
            setImageResource(android.R.drawable.ic_btn_speak_now)
            setBackgroundColor(Color.TRANSPARENT)
            setOnClickListener { startListening() }
        }
        val sendBtn = ImageButton(this).apply {
            setImageResource(android.R.drawable.ic_menu_send)
            setBackgroundColor(Color.TRANSPARENT)
            setOnClickListener { send(input.text.toString()) }
        }
        inputRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            visibility = View.GONE
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(10), dp(2), dp(4), dp(2))
            background = GradientDrawable().apply { setColor(Color.WHITE); cornerRadius = dp(20).toFloat() }
            addView(input, LinearLayout.LayoutParams(dp(200), LinearLayout.LayoutParams.WRAP_CONTENT))
            addView(mic, LinearLayout.LayoutParams(dp(40), dp(40)))
            addView(sendBtn, LinearLayout.LayoutParams(dp(40), dp(40)))
        }

        // Order matters: the character is last so it stays put when the bubble/input grow upward.
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            addView(bubbleScroll)
            addView(confirmRow)
            addView(inputRow)
            val big = character is ModelCharacterView
            addView(character.view, LinearLayout.LayoutParams(dp(if (big) 170 else 140), dp(if (big) 220 else 170)))
        }

        params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL or
                WindowManager.LayoutParams.FLAG_HARDWARE_ACCELERATED,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.BOTTOM or Gravity.START
            x = dp(20); y = dp(80)
            softInputMode = WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE
        }

        idle = IdleBehavior(this)
        character.view.setOnTouchListener(touchListener())
        wm.addView(root, params)
        idle.start()
        startupNote?.let { showBubble(it, 8_000) }
    }

    private fun createCharacter(): CharacterView {
        val f = settings.modelFile()
        if (f.exists()) {
            try {
                return ModelCharacterView(this, f, AnimMapping.parse(settings.animMapping), settings.yawOffset, settings.pitchOffset)
            } catch (t: Throwable) {
                CrashLog.record(this, t)
                startupNote = "I couldn't load the 3D model (${t.javaClass.simpleName}), so I'm using the drawn one."
            }
        }
        return PlaceholderCharacterView(this).apply {
            setBodyColor(settings.color(settings.bodyColor, 0xFFFFC1D6.toInt()))
            setLook(settings.look, settings.color(settings.hairColor, 0xFF7A4B8C.toInt()))
        }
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
    override fun positionFraction(): Float =
        params.x.toFloat() / max(1, dm.widthPixels - root.width).toFloat()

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

    private fun closeChat() { if (chatOpen) toggleChat() }

    private fun showBubble(text: String, hideAfterMs: Long = 0) {
        handler.removeCallbacks(hideBubble)
        bubble.text = text
        bubbleScroll.visibility = View.VISIBLE
        bubbleScroll.scrollTo(0, 0)
        if (hideAfterMs > 0) handler.postDelayed(hideBubble, hideAfterMs)
    }

    private fun startListening() {
        if (checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) != android.content.pm.PackageManager.PERMISSION_GRANTED) {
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

    // ---------- confirmation prompts ----------

    private fun confirm(question: String, onYes: () -> Unit) {
        pending = onYes
        confirmText.text = question
        confirmRow.visibility = View.VISIBLE
        handler.removeCallbacks(confirmTimeout)
        handler.postDelayed(confirmTimeout, 30_000)
    }

    private fun clearPending() {
        pending = null
        confirmRow.visibility = View.GONE
        handler.removeCallbacks(confirmTimeout)
    }

    private fun cancelPending(msg: String) { clearPending(); showBubble(msg, 3_000) }

    // ---------- sending ----------

    private fun send(raw: String) {
        val text = raw.trim()
        if (text.isEmpty() || busy) return
        input.setText("")

        // Short movement commands are handled instantly, with no AI call.
        CommandParser.parse(text)?.let { handleLocal(text, it); return }

        history += ChatMessage(true, text)
        ask(allowFollowUp = true)
    }

    private fun handleLocal(userText: String, c: CommandParser.Local) {
        closeChat()
        when {
            c.sleep -> idle.sleepNow()
            c.wake -> idle.poke()
            c.speedDelta != 0 -> idle.speedPx = (idle.speedPx + c.speedDelta).coerceIn(2, 14)
            c.cmd != null -> idle.command(c.cmd)
        }
        history += ChatMessage(true, userText)
        history += ChatMessage(false, "[happy] ${c.say}")
        settings.saveHistory(history)
        showBubble(c.say, 3_000)
        voice.speak(c.say) {}
    }

    private fun ask(allowFollowUp: Boolean) {
        busy = true
        idle.paused = true
        showBubble("…")

        scope.launch {
            val canControl = settings.fullControl && PalAccessibilityService.instance != null
            val raw = try {
                backend.reply(Persona.systemPrompt(settings, canControl), history.toList())
            } catch (e: CancellationException) {
                throw e
            } catch (e: Throwable) {
                CrashLog.record(this@OverlayService, e)
                history.removeAt(history.lastIndex)          // keep roles alternating
                busy = false
                idle.paused = chatOpen
                character.setState(CharState.SAD)
                showBubble((e.message ?: e.javaClass.simpleName).take(140), 6_000)
                return@launch
            }
            val reply = Persona.parse(raw)
            history += ChatMessage(false, raw)
            settings.saveHistory(history)
            reply.memories.forEach { settings.addMemory(it) }
            busy = false

            character.setState(reply.emotion)
            if (reply.text.isNotBlank()) showBubble(reply.text) else bubbleScroll.visibility = View.GONE
            reply.actions.forEach { runAction(it, allowFollowUp) }

            val done: () -> Unit = {
                idle.refresh()
                idle.paused = chatOpen
                if (reply.text.isNotBlank()) showBubble(reply.text, 6_000L + reply.text.length * 60L)
            }
            if (reply.text.isBlank()) done() else voice.speak(reply.text) { done() }
        }
    }

    // ---------- actions ----------

    private fun note(msg: String) = showBubble(msg, 5_000)

    private fun withControl(block: (PalAccessibilityService) -> Unit) {
        val svc = PalAccessibilityService.instance
        if (!settings.fullControl || svc == null) {
            note("Turn on Full control in the DeskPal app first.")
            return
        }
        block(svc)
    }

    /** Runs after the chat window is closed, so the accessibility service sees the app underneath. */
    private fun afterChatClosed(block: () -> Unit) {
        closeChat()
        handler.postDelayed(block, 500)
    }

    private fun runAction(a: Action, allowFollowUp: Boolean) {
        when (a.name) {
            "move_left" -> { closeChat(); idle.command(IdleBehavior.Cmd.LEFT) }
            "move_right" -> { closeChat(); idle.command(IdleBehavior.Cmd.RIGHT) }
            "stop" -> idle.command(IdleBehavior.Cmd.STOP, 30_000)
            "sleep" -> { closeChat(); idle.sleepNow() }

            "open_app" -> {
                val app = DeviceActions.findApp(this, a.arg)
                if (app == null) note("I couldn't find an app called \"${a.arg}\".")
                else { closeChat(); DeviceActions.openApp(this, app) }
            }
            "open_url" -> if (!DeviceActions.openUrl(this, a.arg)) note("I can only open web links.") else closeChat()
            "take_photo" -> { closeChat(); if (!DeviceActions.openCamera(this)) note("I couldn't open the camera.") }
            "torch_on" -> if (!DeviceActions.torch(this, true)) note("I couldn't reach the flashlight.")
            "torch_off" -> if (!DeviceActions.torch(this, false)) note("I couldn't reach the flashlight.")

            "uninstall_app" -> {
                val app = DeviceActions.findApp(this, a.arg)
                when {
                    app == null -> note("I couldn't find an app called \"${a.arg}\".")
                    DeviceActions.isProtected(this, app.pkg) -> note("${app.label} is a system app, so I can't remove it.")
                    else -> confirm("Uninstall ${app.label}? Android will ask you to confirm again.") {
                        closeChat(); DeviceActions.uninstall(this, app.pkg)
                    }
                }
            }

            "go_home" -> withControl { it.home() }
            "go_back" -> withControl { it.back() }
            "recents" -> withControl { it.recents() }
            "notifications" -> withControl { it.notifications() }
            "screenshot" -> withControl { if (!it.screenshot()) note("Screenshots need Android 9 or newer.") }
            "scroll_down" -> withControl { svc -> afterChatClosed { svc.scroll(true) } }
            "scroll_up" -> withControl { svc -> afterChatClosed { svc.scroll(false) } }
            "tap" -> withControl { svc ->
                confirm("Tap \"${a.arg}\" on the screen?") {
                    afterChatClosed { if (!svc.tapText(a.arg)) note("I couldn't find \"${a.arg}\" on screen.") }
                }
            }
            "read_screen" -> withControl { svc ->
                if (!allowFollowUp) { note("I already took a look once."); return@withControl }
                confirm("Let me look at your screen? Its text will be sent to the AI service.") {
                    afterChatClosed {
                        val t = svc.screenText()
                        if (t.isBlank()) note("I couldn't read anything on this screen.")
                        else { history += ChatMessage(true, "(Screen text: $t)"); ask(allowFollowUp = false) }
                    }
                }
            }
            else -> note("I don't know how to do \"${a.name}\" yet.")
        }
    }

    override fun onDestroy() {
        scope.cancel()
        handler.removeCallbacksAndMessages(null)
        if (::idle.isInitialized) idle.stop()
        if (::voice.isInitialized) voice.shutdown()
        if (::character.isInitialized) character.release()
        if (::root.isInitialized) runCatching { wm.removeView(root) }
        running = false
        super.onDestroy()
    }
}
