package com.example.deskpal.ai

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/**
 * Hermes AI backend — ties DeskPal directly into Hermes (Chief Project Manager &
 * Chief Orchestrator of ARTHURCORP) via the local Hermes Gateway server.
 *
 * Instead of calling a third-party model directly, DeskPal sends your message to
 * the Hermes Gateway running on your device (http://<device-ip>:4111/api/chat).
 * The gateway injects Arthurcorp knowledge (PROJECT_MEMORY.md, team memory,
 * knowledge-base search results) as system context and forwards to NVIDIA
 * inference — so you're chatting with Hermes, not a generic model.
 *
 * Configure in DeskPal settings:
 *   hermesBase  – Hermes Gateway base URL (default http://127.0.0.1:4111/api/v1)
 *   hermesKey   – NVIDIA API key (used by the gateway for inference)
 *   hermesModel – NVIDIA model name used by the gateway
 *
 * Start the gateway on your device:
 *   python3 /root/ai-workspace/hermes_gateway_server.py
 *
 * Collaborator: ARTHURCORP
 */
class HermesBackend(
    private val ctx: Context,
    private val hermesBase: String,
    private val hermesKey: String,
    private val hermesModel: String,
) : LlmBackend {

    override suspend fun reply(system: String, history: List<ChatMessage>): String =
        withContext(Dispatchers.IO) {
            val lastUser = history.lastOrNull { it.fromUser }?.text ?: ""

            val msgs = JSONArray().put(JSONObject().put("role", "system").put("content", system))
            history.takeLast(20).dropWhile { !it.fromUser }.forEach {
                msgs.put(
                    JSONObject()
                        .put("role", if (it.fromUser) "user" else "assistant")
                        .put("content", it.text)
                )
            }
            msgs.put(JSONObject().put("role", "user").put("content", lastUser))

            val body = JSONObject()
                .put("message", lastUser)
                .put("context_id", "deskpal")
                .put("history", msgs.optJSONArray(1)) // skip the system message
                .put("system", system)

            val chatUrl = hermesBase.trimEnd('/') + "/api/chat"
            val conn = (URL(chatUrl).openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 15_000
                readTimeout = 120_000
                doOutput = true
                setRequestProperty("content-type", "application/json")
            }
            try {
                conn.outputStream.use { it.write(body.toString().toByteArray()) }
                val code = conn.responseCode
                val stream = if (code in 200..299) conn.inputStream else conn.errorStream
                val text = stream?.bufferedReader()?.use { it.readText() } ?: ""
                if (code !in 200..299) throw IOException("Hermes Gateway error $code: ${text.take(200)}")
                val result = JSONObject(text)
                result.optString("response", "").takeIf { it.isNotBlank() }
                    ?: throw IOException("Hermes sent an empty reply.")
            } finally {
                conn.disconnect()
            }
        }
}
