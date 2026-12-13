package com.example.deskpal

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.text.InputType
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.RadioButton
import android.widget.RadioGroup
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast

/** Minimal settings screen: persona, AI backend, permissions, start/stop. */
class MainActivity : Activity() {
    private lateinit var s: AppSettings

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        s = AppSettings(this)
        val pad = (16 * resources.displayMetrics.density).toInt()

        fun label(t: String) = TextView(this).apply { text = t; setPadding(0, pad, 0, 0) }
        fun field(hintText: String, value: String, secret: Boolean = false) = EditText(this).apply {
            hint = hintText
            setText(value)
            setSingleLine()
            if (secret) inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
        }

        val name = field("Character name", s.name)
        val apiKey = field("Anthropic API key", s.apiKey, secret = true)
        val model = field("Model", s.model)
        val localPath = field("Local model path", s.localModelPath)

        val cloud = RadioButton(this).apply { text = "Cloud (Claude API)"; id = 1 }
        val local = RadioButton(this).apply { text = "On-device (MediaPipe .task model)"; id = 2 }
        val group = RadioGroup(this).apply {
            addView(cloud); addView(local)
            check(if (s.backend == "local") 2 else 1)
        }

        fun save() {
            s.name = name.text.toString().ifBlank { "Mimi" }
            s.apiKey = apiKey.text.toString().trim()
            s.model = model.text.toString().ifBlank { "claude-haiku-5-5" }
            s.localModelPath = localPath.text.toString().ifBlank { s.defaultLocalModelPath() }
            s.backend = if (group.checkedRadioButtonId == 2) "local" else "cloud"
        }

        val overlayBtn = Button(this).apply {
            text = "1. Allow display over other apps"
            setOnClickListener {
                startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName")))
            }
        }
        val micBtn = Button(this).apply {
            text = "2. Allow microphone (and notifications)"
            setOnClickListener {
                val perms = mutableListOf(Manifest.permission.RECORD_AUDIO)
                if (Build.VERSION.SDK_INT >= 33) perms += Manifest.permission.POST_NOTIFICATIONS
                requestPermissions(perms.toTypedArray(), 1)
            }
        }
        val startBtn = Button(this).apply {
            text = "3. Start companion"
            setOnClickListener {
                if (!Settings.canDrawOverlays(this@MainActivity)) {
                    Toast.makeText(this@MainActivity, "Grant the overlay permission first", Toast.LENGTH_LONG).show()
                    return@setOnClickListener
                }
                save()
                stopService(Intent(this@MainActivity, OverlayService::class.java))
                startForegroundService(Intent(this@MainActivity, OverlayService::class.java))
                Toast.makeText(this@MainActivity, "Started. Tap your companion to chat.", Toast.LENGTH_LONG).show()
            }
        }
        val stopBtn = Button(this).apply {
            text = "Stop companion"
            setOnClickListener { stopService(Intent(this@MainActivity, OverlayService::class.java)) }
        }

        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad * 2, pad, pad)
            addView(TextView(context).apply { text = "DeskPal"; textSize = 26f })
            addView(label("Name")); addView(name)
            addView(label("AI backend")); addView(group)
            addView(apiKey); addView(model); addView(localPath)
            addView(label("Setup"))
            addView(overlayBtn); addView(micBtn); addView(startBtn); addView(stopBtn)
        }
        setContentView(ScrollView(this).apply { addView(col) })
    }
}
