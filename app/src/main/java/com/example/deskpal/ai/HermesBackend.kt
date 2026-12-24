package com.example.deskpal.ai

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/**
 * Hermes AI backend — ties DeskPal into Arthurcorp's knowledge operations system.
 *
 * Instead of calling a third-party model directly, Hermes loads context from the
 * Arthurcorp memory service (http://127.0.0.1:4105 by default), injects the
 * project memory and organisation knowledge as system context, then forwards the
 * conversation to the configured NVIDIA inference endpoint (the same endpoint
 * used by the Arthurcorp agent bridges).
 *
 * Configure in DeskPal settings:
 *   hermesBase  – memory service base URL (default http://127.0.0.1:4105/api/v1)
 *   hermesKey   – NVIDIA API key for inference fallback
 *   hermesModel – NVIDIA model name (default nemotron-3.5-super-vl-120b-a12b)
 */
class HermesBackend(
    private val ctx: Context,
    private val hermesBase: String,
    private val hermesKey: String,
    private val hermesModel: String,
) : LlmBackend {

    private fun memorySearch(query: String, limit: Int = 5): String {
        try {
            val url = URL("$hermesBase/memory/search?q=${java.net.URLEncoder.encode(query, "UTF-8")}&limit=$limit")
            val conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                connectTimeout = 8_000
                readTimeout = 15_000
                setRequestProperty("Accept", "application/json")
            }
            conn.responseCode.takeIf { it in 200..299 } ?: throw IOException("Memory search HTTP ${conn.responseCode}")
            val text = conn.inputStream.bufferedReader().use { it.readText() } ?: ""
            conn.disconnect()
            val arr = JSONObject(text).optJSONArray("records") ?: return ""
            val sb = StringBuilder()
            for (i in 0 until arr.length()) {
                val o = arr.getJSONObject(i)
                sb.append("• [${o.optString("agent_id", "?")}] ${o.optString("title", "")}: ")
                sb.append(o.optString("content", "").take(200)).append("\n")
            }
            return sb.toString()
        } catch (e: Exception) {
            // Memory service may not be running — degrade gracefully.
            return "(Arthurcorp memory service unreachable: ${e.message})"
        }
    }

    private fun loadProjectMemory(): String {
        try {
            val f = File("/root/ai-workspace/PROJECT_MEMORY.md")
            if (!f.exists()) return "(No PROJECT_MEMORY.md found)"
            val text = f.readText().take(1500)
            return "PROJECT MEMORY:\n$text\n---"
        } catch (e: Exception) {
            return "(Could not read PROJECT_MEMORY.md: ${e.message})"
        }
    }

    private fun loadTeamMemory(): String {
        try {
            val f = File("/root/ai-workspace/ARTHURCORP_TEAM_MEMORY.md")
            if (!f.exists()) return "(No ARTHURCORP_TEAM_MEMORY.md found)"
            val text = f.readText().take(1500)
            return "TEAM MEMORY:\n$text\n---"
        } catch (e: Exception) {
            return "(Could not read ARTHURCORP_TEAM_MEMORY.md: ${e.message})"
        }
    }

    override suspend fun reply(system: String, history: List<ChatMessage>): String =
        withContext(Dispatchers.IO) {
            // 1. Search Arthurcorp memory for relevant context
            val lastUser = history.lastOrNull { it.fromUser }?.text ?: ""
            val memoryCtx = memorySearch(lastUser)

            // 2. Build augmented system prompt with Arthurcorp knowledge
            val augmentedSystem = buildString {
                append(system)
                append("\n\n--- ARTHURCORP CONTEXT ---")
                append(loadTeamMemory())
                append(loadProjectMemory())
                if (memoryCtx.isNotBlank()) {
                    append("RELEVANT MEMORY:\n")
                    append(memoryCtx)
                }
                append("---")
                append("\nYou are Hermes, Chief Project Manager & Chief Orchestrator of ARTHURCORP. ")
                append("Answer as ARTHURCORP's project manager: concise, capable, composed, collaborative. ")
                append("Report to Arthur. Do not fabricate agent reviews or test results. ")
                append("Use the Arthurcorp knowledge base above as authoritative context.")
            }

            // 3. Forward to NVIDIA inference (same endpoint Arthurcorp bridges use)
            if (hermesModel.isBlank()) {
                throw IOException("Set the Hermes/NVIDIA model name in DeskPal settings.")
            }
            val msgs = JSONArray().put(JSONObject().put("role", "system").put("content", augmentedSystem))
            history.takeLast(20).dropWhile { !it.fromUser }.forEach {
                msgs.put(
                    JSONObject()
                        .put("role", if (it.fromUser) "user" else "assistant")
                        .put("content", it.text)
                )
            }
            val body = JSONObject()
                .put("model", hermesModel)
                .put("messages", msgs)
                .put("max_tokens", 1024)
                .put("temperature", 0.7)

            val conn = (URL("https://integrate.api.nvidia.com/v1/chat/completions").openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 15_000
                readTimeout = 60_000
                doOutput = true
                setRequestProperty("content-type", "application/json")
                if (hermesKey.isNotBlank()) setRequestProperty("Authorization", "Bearer $hermesKey")
            }
            try {
                conn.outputStream.use { it.write(body.toString().toByteArray()) }
                val code = conn.responseCode
                val stream = if (code in 200..299) conn.inputStream else conn.errorStream
                val text = stream?.bufferedReader()?.use { it.readText() } ?: ""
                if (code !in 200..299) throw IOException("NVIDIA API error $code: ${text.take(200)}")
                val content = JSONObject(text).getJSONArray("choices").getJSONObject(0)
                    .getJSONObject("message").optString("content", "")
                if (content.isBlank()) throw IOException("The model sent an empty reply.")
                content
            } finally {
                conn.disconnect()
            }
        }
}
