package com.example.deskpal

import android.content.Context
import com.example.deskpal.ai.CloudLlmBackend
import com.example.deskpal.ai.LlmBackend
import com.example.deskpal.ai.LocalLlmBackend
import com.example.deskpal.ai.OpenAiCompatBackend
import java.io.File

class AppSettings(private val ctx: Context) {
    private val p = ctx.getSharedPreferences("deskpal", Context.MODE_PRIVATE)

    private fun str(key: String, def: String) = p.getString(key, def) ?: def
    private fun put(key: String, v: String) = p.edit().putString(key, v).apply()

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

    var name: String
        get() = str("name", "Mimi")
        set(v) = put("name", v)

    var localModelPath: String
        get() = str("localModelPath", defaultLocalModelPath())
        set(v) = put("localModelPath", v)

    fun defaultLocalModelPath(): String =
        File(ctx.getExternalFilesDir(null), "model.task").absolutePath

    fun createBackend(): LlmBackend = when (backend) {
        "local" -> LocalLlmBackend(ctx, localModelPath)
        "cloud" -> CloudLlmBackend(apiKey, model)
        else -> OpenAiCompatBackend(compatBase, compatKey, compatModel)
    }

    fun systemPrompt(): String = Persona.systemPrompt(name)

    companion object {
        const val GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
        // "-latest" alias so the preset doesn't go stale; edit if Google renames it.
        const val GEMINI_MODEL = "gemini-flash-latest"
    }
}
