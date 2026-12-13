package com.example.deskpal.ai

data class ChatMessage(val fromUser: Boolean, val text: String)

/** Anything that can turn a chat history into the character's next reply. */
interface LlmBackend {
    suspend fun reply(system: String, history: List<ChatMessage>): String
}
