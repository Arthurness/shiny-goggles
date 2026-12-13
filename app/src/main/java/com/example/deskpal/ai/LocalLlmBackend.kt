package com.example.deskpal.ai

import android.content.Context
import com.google.mediapipe.tasks.genai.llminference.LlmInference
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.io.IOException

/**
 * On-device inference via MediaPipe LLM Inference (e.g. a Gemma .task model).
 * Copy the model to [modelPath], for example:
 *   adb push model.task /sdcard/Android/data/com.example.deskpal/files/model.task
 */
class LocalLlmBackend(private val ctx: Context, private val modelPath: String) : LlmBackend {
    private var llm: LlmInference? = null

    private fun engine(): LlmInference {
        llm?.let { return it }
        if (!File(modelPath).exists()) throw IOException("No model file at $modelPath")
        val options = LlmInference.LlmInferenceOptions.builder()
            .setModelPath(modelPath)
            .setMaxTokens(512)
            .build()
        return LlmInference.createFromOptions(ctx, options).also { llm = it }
    }

    override suspend fun reply(system: String, history: List<ChatMessage>): String =
        withContext(Dispatchers.Default) {
            // Gemma-style chat template. Adjust if you use a different model family.
            val sb = StringBuilder()
            sb.append("<start_of_turn>user\n").append(system).append("<end_of_turn>\n")
            history.takeLast(10).forEach {
                sb.append(if (it.fromUser) "<start_of_turn>user\n" else "<start_of_turn>model\n")
                sb.append(it.text).append("<end_of_turn>\n")
            }
            sb.append("<start_of_turn>model\n")
            engine().generateResponse(sb.toString()).trim()
        }
}
