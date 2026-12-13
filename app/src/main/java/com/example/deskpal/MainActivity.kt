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
import java.io.File

/** Settings screen: persona, AI backend, model import, permissions, start/stop. */
class MainActivity : Activity() {
    private lateinit var s: AppSettings
    private lateinit var modelStatus: TextView
    private lateinit var localPath: EditText
    private val pickModel = 42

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

        // 1 = Claude, 2 = on-device, 3 = OpenAI-compatible (Gemini etc.)
        val compat = RadioButton(this).apply { text = "Gemini / OpenAI-compatible (free options)"; id = 3 }
        val cloud = RadioButton(this).apply { text = "Claude API (paid)"; id = 1 }
        val local = RadioButton(this).apply { text = "On-device model (offline)"; id = 2 }
        val group = RadioGroup(this).apply {
            addView(compat); addView(cloud); addView(local)
            check(when (s.backend) { "local" -> 2; "cloud" -> 1; else -> 3 })
        }

        val compatBase = field("Base URL", s.compatBase)
        val compatKey = field("API key", s.compatKey, secret = true)
        val compatModel = field("Model name", s.compatModel)
        val geminiPreset = Button(this).apply {
            text = "Fill in Gemini settings"
            setOnClickListener {
                compatBase.setText(AppSettings.GEMINI_BASE)
                compatModel.setText(AppSettings.GEMINI_MODEL)
                group.check(3)
            }
        }

        val apiKey = field("Anthropic API key", s.apiKey, secret = true)
        val model = field("Claude model", s.model)

        localPath = field("Local model path", s.localModelPath)
        modelStatus = TextView(this)
        val importBtn = Button(this).apply {
            text = "Choose model file (.task)…"
            setOnClickListener {
                startActivityForResult(
                    Intent(Intent.ACTION_OPEN_DOCUMENT)
                        .addCategory(Intent.CATEGORY_OPENABLE)
                        .setType("*/*"),
                    pickModel
                )
            }
        }

        fun save() {
            s.name = name.text.toString().ifBlank { "Mimi" }
            s.compatBase = compatBase.text.toString().trim()
            s.compatKey = compatKey.text.toString().trim()
            s.compatModel = compatModel.text.toString().trim()
            s.apiKey = apiKey.text.toString().trim()
            s.model = model.text.toString().ifBlank { "claude-haiku-5-5" }
            s.localModelPath = localPath.text.toString().ifBlank { s.defaultLocalModelPath() }
            s.backend = when (group.checkedRadioButtonId) { 2 -> "local"; 1 -> "cloud"; else -> "openai" }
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
            addView(label("Gemini / OpenAI-compatible"))
            addView(geminiPreset); addView(compatBase); addView(compatKey); addView(compatModel)
            addView(label("Claude"))
            addView(apiKey); addView(model)
            addView(label("On-device model"))
            addView(importBtn); addView(modelStatus); addView(localPath)
            addView(label("Setup"))
            addView(overlayBtn); addView(micBtn); addView(startBtn); addView(stopBtn)
        }
        setContentView(ScrollView(this).apply { addView(col) })
        refreshModelStatus()
    }

    private fun refreshModelStatus() {
        val f = File(s.localModelPath)
        modelStatus.text = if (f.exists()) {
            "Model ready: ${f.name} (${f.length() / (1024 * 1024)} MB)"
        } else {
            "No model imported yet."
        }
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == pickModel && resultCode == RESULT_OK) data?.data?.let { importModel(it) }
    }

    /** Copies the chosen file into the app's private storage (no Android/data access needed). */
    private fun importModel(uri: Uri) {
        modelStatus.text = "Importing… large files take a minute or two. Keep this screen open."
        Thread {
            val dest = File(s.defaultLocalModelPath())
            val tmp = File(dest.path + ".part")
            try {
                val input = contentResolver.openInputStream(uri) ?: throw java.io.IOException("Can't open that file")
                input.use { i -> tmp.outputStream().use { o -> i.copyTo(o, 1 shl 20) } }
                if (dest.exists()) dest.delete()
                if (!tmp.renameTo(dest)) throw java.io.IOException("Couldn't save the model")
                s.localModelPath = dest.absolutePath
                runOnUiThread {
                    localPath.setText(dest.absolutePath)
                    refreshModelStatus()
                    Toast.makeText(this, "Model imported. Choose On-device and press Start.", Toast.LENGTH_LONG).show()
                }
            } catch (e: Exception) {
                tmp.delete()
                runOnUiThread { modelStatus.text = "Import failed: ${e.message}" }
            }
        }.start()
    }
}
