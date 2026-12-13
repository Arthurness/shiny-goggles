package com.example.deskpal

import android.content.Context
import com.example.deskpal.ai.CloudLlmBackend
import com.example.deskpal.ai.LlmBackend
import com.example.deskpal.ai.LocalLlmBackend
import java.io.File

class AppSettings(private val ctx: Context) {
    private val p = ctx.getSharedPreferences("deskpal", Context.MODE_PRIVATE)

    var backend: String
        get() = p.getString("backend", "cloud") ?: "cloud"
        set(v) = p.edit().putString("backend", v).apply()

    var apiKey: String
        get() = p.getString("apiKey", "") ?: ""
        set(v) = p.edit().putString("apiKey", v).apply()

    var model: String
        get() = p.getString("model", "claude-haiku-5-5") ?: "claude-haiku-5-5"
        set(v) = p.edit().putString("model", v).apply()

    var name: String
        get() = p.getString("name", "Mimi") ?: "Mimi"
        set(v) = p.edit().putString("name", v).apply()

    var localModelPath: String
        get() = p.getString("localModelPath", defaultLocalModelPath()) ?: defaultLocalModelPath()
        set(v) = p.edit().putString("localModelPath", v).apply()

    fun defaultLocalModelPath(): String =
        File(ctx.getExternalFilesDir(null), "model.task").absolutePath

    fun createBackend(): LlmBackend =
        if (backend == "local") LocalLlmBackend(ctx, localModelPath)
        else CloudLlmBackend(apiKey, model)

    fun systemPrompt(): String = Persona.systemPrompt(name)
}
