package com.example.deskpal.character

/** Chooses which animation in the 3D model plays for each CharState. */
object AnimMapping {
    private val keywords = linkedMapOf(
        CharState.STAND to listOf("idle", "stand", "breath", "rest"),
        CharState.WALK to listOf("walk", "run", "jog"),
        CharState.SLEEP to listOf("sleep", "nap", "lie"),
        CharState.TALK to listOf("talk", "speak", "chat", "gesture"),
        CharState.HAPPY to listOf("happy", "joy", "wave", "cheer", "dance", "jump", "clap"),
        CharState.SAD to listOf("sad", "cry", "sulk"),
        CharState.SURPRISED to listOf("surpris", "shock", "startle", "scare"),
    )

    /** Guess by animation name. */
    fun auto(names: List<String>): Map<CharState, String> {
        val out = linkedMapOf<CharState, String>()
        for ((state, words) in keywords) {
            val hit = names.firstOrNull { n -> words.any { w -> n.lowercase().contains(w) } }
            if (hit != null) out[state] = hit
        }
        return out
    }

    /** Text form shown in settings: one "STATE=Animation name" per line. */
    fun format(map: Map<CharState, String>): String = map.entries.joinToString("\n") { "${it.key.name}=${it.value}" }

    fun parse(text: String): Map<CharState, String> {
        val out = linkedMapOf<CharState, String>()
        text.lines().forEach { line ->
            val key = line.substringBefore('=', "").trim().uppercase()
            val value = line.substringAfter('=', "").trim()
            val state = CharState.values().firstOrNull { it.name == key }
            if (state != null && value.isNotEmpty()) out[state] = value
        }
        return out
    }

    /** Index of the animation to play for [state], or -1 if the model has none. */
    fun resolve(state: CharState, names: List<String>, map: Map<CharState, String>): Int {
        val guessed = auto(names)
        fun find(n: String?): Int {
            if (n.isNullOrBlank()) return -1
            val exact = names.indexOfFirst { it.equals(n, ignoreCase = true) }
            return if (exact >= 0) exact else names.indexOfFirst { it.contains(n, ignoreCase = true) }
        }
        val chain = when (state) {
            CharState.STAND -> listOf(CharState.STAND)
            CharState.WALK -> listOf(CharState.WALK, CharState.STAND)
            CharState.SLEEP -> listOf(CharState.SLEEP, CharState.STAND)
            CharState.TALK -> listOf(CharState.TALK, CharState.STAND)
            else -> listOf(state, CharState.TALK, CharState.STAND)
        }
        for (s in chain) {
            val i = find(map[s] ?: guessed[s])
            if (i >= 0) return i
        }
        return if (names.isNotEmpty()) 0 else -1
    }
}
