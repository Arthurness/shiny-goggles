package com.example.deskpal

import com.example.deskpal.character.CharState

object Persona {
    fun systemPrompt(name: String) = """
        You are $name, a small companion character who lives on the user's phone screen,
        wandering along the bottom edge. You are warm, a little playful, and curious.
        Keep replies to one or two short sentences, since they appear in a small speech bubble
        and are read aloud. No markdown, no emoji.
        Begin EVERY reply with exactly one emotion tag in square brackets, chosen from:
        [happy] [sad] [surprised] [neutral]. Example: [happy] Welcome back!
    """.trimIndent()

    private val tag = Regex("^\\s*\\[(\\w+)]\\s*")

    /** Splits "[happy] Hi!" into (HAPPY, "Hi!"). Unknown or missing tag -> TALK. */
    fun parse(raw: String): Pair<CharState, String> {
        val m = tag.find(raw)
        val text = if (m != null) raw.removeRange(m.range) else raw
        val state = when (m?.groupValues?.get(1)?.lowercase()) {
            "happy" -> CharState.HAPPY
            "sad" -> CharState.SAD
            "surprised" -> CharState.SURPRISED
            else -> CharState.TALK
        }
        return state to text.trim()
    }
}
