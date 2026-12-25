package com.arthurcorp.iris

import android.os.Bundle
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import com.google.gson.Gson
import com.squareup.okhttp3.*
import java.io.IOException
import java.util.concurrent.TimeUnit

class ChatActivity : AppCompatActivity() {

    private lateinit var client: OkHttpClient
    private lateinit var gson: Gson

    // Bridge URLs matching ARTHURCORP workshop
    private val bridges = mapOf(
        "opencode" to "http://10.0.2.2:4100/",
        "aider" to "http://10.0.2.2:4101/",
        "pi" to "http://10.0.2.2:4102/",
        "deepseek" to "http://10.0.2.2:4103/",
        "cline" to "http://10.0.2.2:4106/"
    )

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_chat)

        client = OkHttpClient.Builder()
            .connectTimeout(10, TimeUnit.SECONDS)
            .readTimeout(60, TimeUnit.SECONDS)
            .build()
        gson = Gson()

        val input: EditText = findViewById(R.id.task_input)
        val send: Button = findViewById(R.id.send_btn)
        val output: TextView = findViewById(R.id.output)

        send.setOnClickListener {
            val text = input.text.toString().trim()
            if (text.isEmpty()) return@setOnClickListener

            output.append("You: $text\n\n")
            input.text.clear()

            // Send to OpenCode bridge (default)
            sendToBridge("opencode", text) { result ->
                runOnUiThread {
                    output.append("Iris: $result\n\n")
                }
            }
        }
    }

    private fun sendToBridge(bridgeKey: String, taskText: String, callback: (String) -> Unit) {
        val url = bridges[bridgeKey] ?: return
        val payload = Gson().toJson(mapOf(
            "task" to taskText,
            "context" to mapOf(
                "task_id" to "iris-${System.currentTimeMillis()}",
                "session_id" to "iris",
                "agent_id" to "iris",
                "source" to "iris"
            )
        ))

        val request = Request.Builder()
            .url(url)
            .post(RequestBody.create(payload, MediaType.get("application/json")))
            .build()

        client.newCall(request).enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) {
                runOnUiThread { callback("Error: ${e.message}") }
            }

            override fun onResponse(call: Call, response: Response) {
                val body = response.body?.string() ?: ""
                try {
                    val json = Gson().fromJson(body, Map::class.java)
                    val success = json["success"] as Boolean
                    val result = json["result"] as? String
                    val error = json["error"] as? String
                    runOnUiThread {
                        if (success) callback(result ?: "No result")
                        else callback("Error: $error")
                    }
                } catch (e: Exception) {
                    runOnUiThread { callback("Parse error: $body") }
                }
            }
        })
    }
}
