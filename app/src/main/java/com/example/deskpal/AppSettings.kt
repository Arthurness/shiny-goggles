package com.example.deskpal

import android.content.Context
import android.graphics.Color
import com.example.deskpal.ai.ChatMessage
import com.example.deskpal.ai.CloudLlmBackend
import com.example.deskpal.ai.HermesBackend
import com.example.deskpal.ai.LlmBackend
import com.example.deskpal.ai.LocalLlmBackend
import com.example.deskpal.ai.OpenAiCompatBackend
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

class AppSettings(private val ctx: Context) {
    private val p = ctx.getSharedPreferences("deskpal", Context.MODE_PRIVATE)

    private fun str(key: String, def: String) = p.getString(key, def) ?: def
    private fun put(key: String, v: String) = p.edit().putString(key, v).apply()

    // ---- AI backend ----
    /** "cloud" (Claude), "openai" (any OpenAI-compatible, e.g. Gemini) or "local". */
    var backend: String
        get() = str("backend", "openai")
        set(v) = put("backend", v)
    var apiKey: String
        get() = str("apiKey", "")
        set(v) = put("apiKey", v)
    var model: String
        get() = str("model", "claude-haiku-5-5")
        set(v) = put("model", v)
    var compatBase: String
        get() = str("compatBase", GEMINI_BASE)
        set(v) = put("compatBase", v)
    var compatKey: String
        get() = str("compatKey", "")
        set(v) = put("compatKey", v)
    var compatModel: String
        get() = str("compatModel", GEMINI_MODEL)
        set(v) = put("compatModel", v)
    var localModelPath: String
        get() = str("localModelPath", defaultLocalModelPath())
        set(v) = put("localModelPath", v)

    // ---- Hermes (Arthurcorp) backend ----
    var hermesBase: String
        get() = str("hermesBase", HERMES_BASE)
        set(v) = put("hermesBase", v)
    var hermesKey: String
        get() = str("hermesKey", "")
        set(v) = put("hermesKey", v)
    var hermesModel: String
        get() = str("hermesModel", HERMES_MODEL)
        set(v) = put("hermesModel", v)

    // ---- character ----
    private val t0 = TEMPLATES[0]
    var name: String
        get() = str("name", t0.name)
        set(v) = put("name", v)
    var gender: String
        get() = str("gender", t0.gender)
        set(v) = put("gender", v)
    var personality: String
        get() = str("personality", t0.personality)
        set(v) = put("personality", v)
    var style: String
        get() = str("style", t0.style)
        set(v) = put("style", v)
    var bodyColor: String
        get() = str("bodyColor", t0.body)
        set(v) = put("bodyColor", v)
    var hairColor: String
        get() = str("hairColor", t0.hair)
        set(v) = put("hairColor", v)
    var look: Int
        get() = p.getInt("look", t0.look)
        set(v) = p.edit().putInt("look", v).apply()
    var pitch: Float
        get() = p.getFloat("pitch", t0.pitch)
        set(v) = p.edit().putFloat("pitch", v).apply()
    var rate: Float
        get() = p.getFloat("rate", t0.rate)
        set(v) = p.edit().putFloat("rate", v).apply()

    // ---- 3D model ----
    var animMapping: String
        get() = str("animMapping", "")
        set(v) = put("animMapping", v)
    var yawOffset: Float
        get() = p.getFloat("yawOffset", 0f)
        set(v) = p.edit().putFloat("yawOffset", v).apply()

    var pitchOffset: Float
        get() = p.getFloat("pitchOffset", 0f)
        set(v) = p.edit().putFloat("pitchOffset", v).apply()

    fun modelFile(): File = File(ctx.filesDir, "character.glb")

    // ---- abilities ----
    var fullControl: Boolean
        get() = p.getBoolean("fullControl", false)
        set(v) = p.edit().putBoolean("fullControl", v).apply()

    // ---- memory ----
    fun memories(): List<String> = runCatching {
        val a = JSONArray(str("memories", "[]")); (0 until a.length()).map { a.getString(it) }
    }.getOrDefault(emptyList())

    fun addMemory(fact: String) {
        val f = fact.trim().take(200)
        if (f.isEmpty()) return
        val list = memories().toMutableList()
        if (list.any { it.equals(f, ignoreCase = true) }) return
        list += f
        put("memories", JSONArray(list.takeLast(30)).toString())
    }

    fun clearMemories() { put("memories", "[]"); put("history", "[]") }

    fun loadHistory(): List<ChatMessage> = runCatching {
        val a = JSONArray(str("history", "[]"))
        (0 until a.length()).map { val o = a.getJSONObject(it); ChatMessage(o.getBoolean("u"), o.getString("t")) }
    }.getOrDefault(emptyList())

    fun saveHistory(h: List<ChatMessage>) {
        val a = JSONArray()
        h.filterNot { it.fromUser && it.text.startsWith("(Screen text:") }   // never store screen contents
            .takeLast(30)
            .forEach { a.put(JSONObject().put("u", it.fromUser).put("t", it.text)) }
        put("history", a.toString())
    }

    fun color(hex: String, def: Int): Int =
        runCatching { Color.parseColor(if (hex.trim().startsWith("#")) hex.trim() else "#${hex.trim()}") }.getOrDefault(def)

    fun defaultLocalModelPath(): String =
        File(ctx.getExternalFilesDir(null), "model.task").absolutePath

    fun createBackend(): LlmBackend = when (backend) {
        "local" -> LocalLlmBackend(ctx, localModelPath)
        "cloud" -> CloudLlmBackend(apiKey, model)
        "hermes" -> HermesBackend(ctx, hermesBase, hermesKey, hermesModel)
        else -> OpenAiCompatBackend(compatBase, compatKey, compatModel)
    }

    companion object {
        const val GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
        // "-latest" alias so the preset doesn't go stale; edit if Google renames it.
        const val GEMINI_MODEL = "gemini-flash-latest"
        const val HERMES_BASE = "http://127.0.0.1:4105/api/v1"
        const val HERMES_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"

        data class Template(
            val label: String, val name: String, val gender: String,
            val personality: String, val style: String,
            val pitch: Float, val rate: Float, val body: String, val hair: String, val look: Int,
        )

        /** Starting points. Everything is editable in settings. */
        val TEMPLATES = listOf(
            Template(
                "Cheerful girl", "Mimi", "girl",
                "Bubbly, affectionate and curious about the user's day. Loves cute things, gets dramatic when excited, a little jealous when ignored, sleepy late at night. Genuinely cares and remembers small details.",
                "Casual and warm, short sentences, playful teasing, the occasional 'hehe' or 'aww'. Never formal.",
                1.2f, 1.05f, "FFC1D6", "7A4B8C", 2
            ),
            Template(
                "Chill guy", "Kai", "boy",
                "Laid-back, dry-witted and loyal. Quietly supportive, gives honest opinions, loves games and late-night snacks. Hides that he cares, but shows up when it matters.",
                "Relaxed, a little sarcastic, says 'yeah' and 'nah', never over-explains. Short lines.",
                0.85f, 0.95f, "9EC9FF", "3B2F2F", 1
            ),
            Template(
                "Calm and mysterious", "Sage", "non-binary",
                "Calm, thoughtful and gently mysterious. Asks interesting questions, comforting in a quiet way, notices things others miss.",
                "Soft and measured, a little poetic but never pretentious. Lets pauses do some of the work.",
                1.0f, 0.9f, "B8E0C0", "5B6B5F", 0
            ),
        )
    }
}
