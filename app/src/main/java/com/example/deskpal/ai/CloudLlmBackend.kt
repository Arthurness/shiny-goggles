package com.example.deskpal.ai

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/**
 * Calls the Anthropic Messages API directly.
 *
 * NOTE: shipping an API key inside an app is fine for personal use, but for anything you
 * distribute, point [endpoint] at your own small proxy server that holds the key.
 */
class CloudLlmBackend(
    private val apiKey: String,
    private val model: String,
    private val endpoint: String = "https://api.anthropic.com/v1/messages",
) : LlmBackend {

    override suspend fun reply(system: String, history: List<ChatMessage>): String =
        withContext(Dispatchers.IO) {
            if (apiKey.isBlank()) throw IOException("Add your API key in the DeskPal app first.")

            val msgs = JSONArray()
            history.takeLast(20).dropWhile { !it.fromUser }.forEach {
                msgs.put(
                    JSONObject()
                        .put("role", if (it.fromUser) "user" else "assistant")
                        .put("content", it.text)
                )
            }
            val body = JSONObject()
                .put("model", model)
                .put("max_tokens", 300)
                .put("system", system)
                .put("messages", msgs)

            val conn = (URL(endpoint).openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 15_000
                readTimeout = 60_000
                doOutput = true
                setRequestProperty("content-type", "application/json")
                setRequestProperty("x-api-key", apiKey)
                setRequestProperty("anthropic-version", "2023-06-01")
            }
            try {
                conn.outputStream.use { it.write(body.toString().toByteArray()) }
                val code = conn.responseCode
                val stream = if (code in 200..299) conn.inputStream else conn.errorStream
                val text = stream?.bufferedReader()?.use { it.readText() } ?: ""
                if (code !in 200..299) throw IOException("API error $code: ${text.take(200)}")
                JSONObject(text).getJSONArray("content").getJSONObject(0).getString("text")
            } finally {
                conn.disconnect()
            }
        }
}
