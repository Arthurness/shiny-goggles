package com.example.deskpal.ai

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/**
 * Works with any server that speaks the OpenAI chat format: Gemini, Groq, OpenRouter,
 * OpenAI, a home Ollama server, and so on. Only the base URL, key and model name change.
 */
class OpenAiCompatBackend(
    private val baseUrl: String,
    private val apiKey: String,
    private val model: String,
) : LlmBackend {

    override suspend fun reply(system: String, history: List<ChatMessage>): String =
        withContext(Dispatchers.IO) {
            if (baseUrl.isBlank() || model.isBlank()) {
                throw IOException("Fill in the base URL and model in the DeskPal app.")
            }
            val msgs = JSONArray().put(JSONObject().put("role", "system").put("content", system))
            history.takeLast(20).dropWhile { !it.fromUser }.forEach {
                msgs.put(
                    JSONObject()
                        .put("role", if (it.fromUser) "user" else "assistant")
                        .put("content", it.text)
                )
            }
            val body = JSONObject()
                .put("model", model)
                .put("messages", msgs)
                .put("max_tokens", 1024) // generous: "thinking" models spend tokens before answering

            val conn = (URL(baseUrl.trimEnd('/') + "/chat/completions").openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 15_000
                readTimeout = 60_000
                doOutput = true
                setRequestProperty("content-type", "application/json")
                if (apiKey.isNotBlank()) setRequestProperty("Authorization", "Bearer $apiKey")
            }
            try {
                conn.outputStream.use { it.write(body.toString().toByteArray()) }
                val code = conn.responseCode
                val stream = if (code in 200..299) conn.inputStream else conn.errorStream
                val text = stream?.bufferedReader()?.use { it.readText() } ?: ""
                if (code !in 200..299) throw IOException("API error $code: ${text.take(200)}")
                val content = JSONObject(text).getJSONArray("choices").getJSONObject(0)
                    .getJSONObject("message").optString("content", "")
                if (content.isBlank()) throw IOException("The model sent an empty reply.")
                content
            } finally {
                conn.disconnect()
            }
        }
}
