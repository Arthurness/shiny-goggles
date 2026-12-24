package com.example.deskpal

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.provider.OpenableColumns
import android.provider.Settings
import android.text.InputType
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.RadioButton
import android.widget.RadioGroup
import android.widget.ScrollView
import android.widget.SeekBar
import android.widget.TextView
import android.widget.Toast
import com.example.deskpal.actions.PalAccessibilityService
import com.example.deskpal.character.AnimMapping
import com.example.deskpal.character.GlbTools
import java.io.File

/** Settings screen: character, AI backend, abilities, model import, permissions, start/stop. */
class MainActivity : Activity() {
    private lateinit var s: AppSettings
    private lateinit var modelStatus: TextView
    private lateinit var localPath: EditText
    private lateinit var controlStatus: TextView
    private lateinit var memoryStatus: TextView
    private lateinit var modelStatus3d: TextView
    private lateinit var animMapField: EditText
    private lateinit var yawField: EditText
    private lateinit var pitchField: EditText
    private lateinit var crashBox: LinearLayout
    private lateinit var crashText: TextView
    private val pickModel = 42
    private val pickCharacter = 43
    private val pickAnimations = 44

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        CrashLog.install(this)
        s = AppSettings(this)
        val pad = (16 * resources.displayMetrics.density).toInt()

        fun label(t: String, big: Boolean = false) = TextView(this).apply {
            text = t; setPadding(0, pad, 0, 0); if (big) textSize = 18f
        }
        fun field(hintText: String, value: String, secret: Boolean = false, multi: Boolean = false) =
            EditText(this).apply {
                hint = hintText
                setText(value)
                if (multi) {
                    inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
                    minLines = 2
                } else {
                    setSingleLine()
                    if (secret) inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
                }
            }

        // ---------- character ----------
        val name = field("Name", s.name)
        val gender = field("Gender (girl, boy, non-binary, anything)", s.gender)
        val personality = field("Personality", s.personality, multi = true)
        val style = field("How they talk", s.style, multi = true)
        val bodyColor = field("Body colour (hex, e.g. FFC1D6)", s.bodyColor)
        val hairColor = field("Hair colour (hex)", s.hairColor)
        val lookCats = RadioButton(this).apply { text = "Cat ears"; id = 10 }
        val lookSpiky = RadioButton(this).apply { text = "Short spiky hair"; id = 11 }
        val lookLong = RadioButton(this).apply { text = "Long hair"; id = 12 }
        val lookGroup = RadioGroup(this).apply {
            orientation = LinearLayout.HORIZONTAL
            addView(lookCats); addView(lookSpiky); addView(lookLong)
            check(10 + s.look.coerceIn(0, 2))
        }

        val pitchLabel = TextView(this)
        val pitchBar = SeekBar(this).apply { max = 150; progress = ((s.pitch - 0.5f) * 100).toInt() }
        pitchBar.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(sb: SeekBar?, p: Int, fromUser: Boolean) { pitchLabel.text = "Voice pitch: %.2f".format(0.5f + p / 100f) }
            override fun onStartTrackingTouch(sb: SeekBar?) {}
            override fun onStopTrackingTouch(sb: SeekBar?) {}
        })
        pitchLabel.text = "Voice pitch: %.2f".format(s.pitch)
        val rateLabel = TextView(this)
        val rateBar = SeekBar(this).apply { max = 150; progress = ((s.rate - 0.5f) * 100).toInt() }
        rateBar.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(sb: SeekBar?, p: Int, fromUser: Boolean) { rateLabel.text = "Speaking speed: %.2f".format(0.5f + p / 100f) }
            override fun onStartTrackingTouch(sb: SeekBar?) {}
            override fun onStopTrackingTouch(sb: SeekBar?) {}
        })
        rateLabel.text = "Speaking speed: %.2f".format(s.rate)

        val templateRow = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            AppSettings.TEMPLATES.forEach { t ->
                addView(Button(context).apply {
                    text = "Start from: ${t.label}"
                    setOnClickListener {
                        name.setText(t.name); gender.setText(t.gender)
                        personality.setText(t.personality); style.setText(t.style)
                        bodyColor.setText(t.body); hairColor.setText(t.hair)
                        lookGroup.check(10 + t.look)
                        pitchBar.progress = ((t.pitch - 0.5f) * 100).toInt()
                        rateBar.progress = ((t.rate - 0.5f) * 100).toInt()
                    }
                })
            }
        }

        memoryStatus = TextView(this)
        val forgetBtn = Button(this).apply {
            text = "Forget everything it remembers about me"
            setOnClickListener { s.clearMemories(); refreshMemory() }
        }

        // ---------- AI backend ----------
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
                    Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"),
                    pickModel
                )
            }
        }

        // ---------- abilities ----------
        val fullControl = CheckBox(this).apply {
            text = "Allow full control (tap, scroll, Home/Back, read screen when I ask)"
            isChecked = s.fullControl
        }
        controlStatus = TextView(this)
        val a11yBtn = Button(this).apply {
            text = "Open Accessibility settings"
            setOnClickListener { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) }
        }
        val restrictedBtn = Button(this).apply {
            text = "Can't switch it on? Open app info"
            setOnClickListener {
                startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
            }
        }

        // ---------- 3D character ----------
        modelStatus3d = TextView(this)
        val importCharBtn = Button(this).apply {
            text = "Choose 3D model (.glb or .obj)…"
            setOnClickListener {
                startActivityForResult(
                    Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"),
                    pickCharacter
                )
            }
        }
        val addAnimBtn = Button(this).apply {
            text = "Add animations from another .glb…"
            setOnClickListener {
                if (!s.modelFile().exists()) {
                    Toast.makeText(this@MainActivity, "Choose a 3D model first", Toast.LENGTH_LONG).show()
                } else {
                    startActivityForResult(
                        Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"),
                        pickAnimations
                    )
                }
            }
        }
        animMapField = field("Which animation for each pose, e.g. WALK=Walking", s.animMapping, multi = true)
        yawField = field("Turn model (degrees) if it faces the wrong way", s.yawOffset.toString())
        pitchField = field("Tilt model (degrees): -90 stands up a model that lies flat", s.pitchOffset.toString())
        val uprightBtn = Button(this).apply {
            text = "Model is lying down? Stand it upright"
            setOnClickListener { pitchField.setText("-90") }
        }
        val removeModelBtn = Button(this).apply {
            text = "Go back to the drawn placeholder"
            setOnClickListener {
                s.modelFile().delete()
                s.animMapping = ""
                animMapField.setText("")
                refresh3d()
            }
        }

        // ---------- last crash ----------
        crashText = TextView(this).apply { textSize = 11f; setTextIsSelectable(true) }
        val copyCrash = Button(this).apply {
            text = "Copy error"
            setOnClickListener {
                (getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager)
                    .setPrimaryClip(ClipData.newPlainText("DeskPal error", CrashLog.last(this@MainActivity)))
                Toast.makeText(this@MainActivity, "Copied", Toast.LENGTH_SHORT).show()
            }
        }
        val clearCrash = Button(this).apply {
            text = "Clear"
            setOnClickListener { CrashLog.clear(this@MainActivity); refreshCrash() }
        }
        crashBox = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(label("Last error (copy this and send it to get it fixed)", big = true))
            addView(crashText)
            addView(LinearLayout(context).apply { orientation = LinearLayout.HORIZONTAL; addView(copyCrash); addView(clearCrash) })
        }

        fun save() {
            s.animMapping = animMapField.text.toString().trim()
            s.yawOffset = yawField.text.toString().trim().toFloatOrNull() ?: 0f
            s.pitchOffset = pitchField.text.toString().trim().toFloatOrNull() ?: 0f
            s.name = name.text.toString().ifBlank { "Mimi" }
            s.gender = gender.text.toString().trim()
            s.personality = personality.text.toString().trim()
            s.style = style.text.toString().trim()
            s.bodyColor = bodyColor.text.toString().trim()
            s.hairColor = hairColor.text.toString().trim()
            s.look = lookGroup.checkedRadioButtonId - 10
            s.pitch = 0.5f + pitchBar.progress / 100f
            s.rate = 0.5f + rateBar.progress / 100f
            s.fullControl = fullControl.isChecked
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
            text = "3. Start / restart companion"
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
            addView(crashBox)

            addView(label("Character", big = true))
            addView(templateRow)
            addView(name); addView(gender); addView(personality); addView(style)
            addView(label("Look")); addView(lookGroup); addView(bodyColor); addView(hairColor)
            addView(pitchLabel); addView(pitchBar); addView(rateLabel); addView(rateBar)
            addView(memoryStatus); addView(forgetBtn)

            addView(label("3D character (optional)", big = true))
            addView(TextView(context).apply {
                text = "Use a .glb file (animations travel inside it). FBX, USD and others can't be loaded on the phone: convert them to .glb first with Blender or a free online converter. .obj works but is grey and has no animations."
            })
            addView(importCharBtn); addView(modelStatus3d); addView(addAnimBtn)
            addView(animMapField); addView(uprightBtn); addView(pitchField); addView(yawField); addView(removeModelBtn)

            addView(label("AI backend", big = true)); addView(group)
            addView(label("Gemini / OpenAI-compatible"))
            addView(geminiPreset); addView(compatBase); addView(compatKey); addView(compatModel)
            addView(label("Claude")); addView(apiKey); addView(model)
            addView(label("On-device model"))
            addView(importBtn); addView(modelStatus); addView(localPath)

            addView(label("Abilities", big = true))
            addView(fullControl); addView(controlStatus); addView(a11yBtn); addView(restrictedBtn)

            addView(label("Setup", big = true))
            addView(overlayBtn); addView(micBtn); addView(startBtn); addView(stopBtn)
        }
        setContentView(ScrollView(this).apply { addView(col) })
        refreshModelStatus()
        refreshMemory()
        refresh3d()
        refreshCrash()
    }

    override fun onResume() {
        super.onResume()
        controlStatus.text = if (PalAccessibilityService.instance != null) {
            "Accessibility service: ON"
        } else {
            "Accessibility service: OFF. Turn on DeskPal under Accessibility. On Android 13+ you may first need app info > three dots > Allow restricted settings."
        }
    }

    private fun refreshCrash() {
        val t = CrashLog.last(this)
        crashBox.visibility = if (t.isBlank()) android.view.View.GONE else android.view.View.VISIBLE
        crashText.text = t
    }

    private fun refresh3d() {
        val f = s.modelFile()
        modelStatus3d.text = if (!f.exists()) {
            "No 3D model. Using the drawn placeholder."
        } else {
            val names = runCatching { GlbTools.animationNames(GlbTools.readJsonOnly(f)) }.getOrDefault(emptyList())
            "3D model ready (${f.length() / (1024 * 1024)} MB). Animations: " +
                if (names.isEmpty()) "none" else names.joinToString(", ")
        }
    }

    private fun displayName(uri: Uri): String =
        contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
            if (it.moveToFirst()) it.getString(0) else null
        } ?: uri.lastPathSegment ?: "file"

    private fun importCharacter(uri: Uri) {
        val name = displayName(uri)
        val ext = name.substringAfterLast('.', "").lowercase()
        if (ext != "glb" && ext != "obj") {
            modelStatus3d.text = "Can't load .$ext directly. Convert it to .glb (Blender or a free online converter) and choose that."
            return
        }
        modelStatus3d.text = "Importing…"
        Thread {
            try {
                val bytes = contentResolver.openInputStream(uri)?.use { it.readBytes() }
                    ?: throw java.io.IOException("Can't open that file")
                val glb = if (ext == "obj") GlbTools.objToGlb(String(bytes, Charsets.UTF_8)) else bytes
                val names = GlbTools.animationNames(GlbTools.readGlb(glb).first)   // validates the file
                s.modelFile().writeBytes(glb)
                s.animMapping = AnimMapping.format(AnimMapping.auto(names))
                runOnUiThread {
                    animMapField.setText(s.animMapping)
                    refresh3d()
                    Toast.makeText(this, "Model imported. Press Start to see it.", Toast.LENGTH_LONG).show()
                }
            } catch (e: Throwable) {
                runOnUiThread { modelStatus3d.text = "Import failed: ${e.message ?: e.javaClass.simpleName}" }
            }
        }.start()
    }

    private fun importAnimations(uri: Uri) {
        val name = displayName(uri)
        if (!name.lowercase().endsWith(".glb")) {
            modelStatus3d.text = "Animation files must be .glb. Convert FBX or others to .glb first."
            return
        }
        modelStatus3d.text = "Adding animations…"
        Thread {
            try {
                val extra = contentResolver.openInputStream(uri)?.use { it.readBytes() }
                    ?: throw java.io.IOException("Can't open that file")
                val (merged, added) = GlbTools.mergeAnimations(
                    s.modelFile().readBytes(), extra, name.substringBeforeLast('.')
                )
                if (added == 0) {
                    runOnUiThread { modelStatus3d.text = "No animations matched this character's bones, so nothing was added. The files need the same skeleton (bone names)." }
                    return@Thread
                }
                s.modelFile().writeBytes(merged)
                val names = GlbTools.animationNames(GlbTools.readGlb(merged).first)
                val have = AnimMapping.parse(s.animMapping)
                val full = LinkedHashMap(AnimMapping.auto(names)); full.putAll(have)
                s.animMapping = AnimMapping.format(full)
                runOnUiThread {
                    animMapField.setText(s.animMapping)
                    refresh3d()
                    Toast.makeText(this, "Added $added animation(s). Press Start to apply.", Toast.LENGTH_LONG).show()
                }
            } catch (e: Throwable) {
                runOnUiThread { modelStatus3d.text = "Adding animations failed: ${e.message ?: e.javaClass.simpleName}" }
            }
        }.start()
    }

    private fun refreshMemory() {
        memoryStatus.text = "Remembers ${s.memories().size} things about you."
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
        if (resultCode != RESULT_OK) return
        val uri = data?.data ?: return
        when (requestCode) {
            pickModel -> importModel(uri)
            pickCharacter -> importCharacter(uri)
            pickAnimations -> importAnimations(uri)
        }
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
