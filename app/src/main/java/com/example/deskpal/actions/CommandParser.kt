package com.example.deskpal.actions

import com.example.deskpal.character.IdleBehavior

/** Instant, offline handling of short movement commands ("go left", "stop", "sleep"). */
object CommandParser {
    data class Local(
        val cmd: IdleBehavior.Cmd? = null,
        val sleep: Boolean = false,
        val wake: Boolean = false,
        val speedDelta: Int = 0,
        val say: String,
    )

    private val filler = setOf(
        "please", "now", "can", "could", "you", "to", "the", "towards", "toward", "go", "walk", "move",
        "run", "head", "turn", "a", "bit", "little", "side", "over", "just", "for", "me", "hey", "ok", "okay"
    )

    fun parse(text: String): Local? {
        val words = text.lowercase().replace(Regex("[^a-z' ]"), " ").trim()
            .split(Regex("\\s+")).filter { it.isNotEmpty() }
        if (words.isEmpty() || words.size > 6) return null
        val rest = words.filterNot { it in filler }
        if (rest.isEmpty()) return null

        return when {
            rest == listOf("left") -> Local(cmd = IdleBehavior.Cmd.LEFT, say = pick("Going left!", "Left it is!", "Off to the left!"))
            rest == listOf("right") -> Local(cmd = IdleBehavior.Cmd.RIGHT, say = pick("Going right!", "Right, on it!", "Off to the right!"))
            rest.all { it in setOf("stop", "stay", "wait", "freeze", "here", "walking", "moving") } &&
                rest.any { it in setOf("stop", "stay", "wait", "freeze") } ->
                Local(cmd = IdleBehavior.Cmd.STOP, say = pick("Okay, staying put.", "Stopped!", "Waiting right here."))
            rest.all { it in setOf("sleep", "nap", "night", "goodnight") } &&
                rest.any { it == "sleep" || it == "nap" } ->
                Local(sleep = true, say = pick("Okay, nap time.", "Night night...", "Zzz, see you later."))
            rest == listOf("wake", "up") || rest == listOf("wake") ->
                Local(wake = true, say = pick("I'm up, I'm up!", "Good morning!", "Hm? Oh, hi!"))
            rest == listOf("come", "here") || rest == listOf("center") || rest == listOf("middle") || rest == listOf("come") ->
                Local(cmd = IdleBehavior.Cmd.CENTER, say = pick("Coming!", "On my way!", "Heading to the middle!"))
            rest == listOf("faster") -> Local(speedDelta = 3, say = "Zoom!")
            rest == listOf("slower") -> Local(speedDelta = -2, say = "Okay, taking it easy.")
            else -> null
        }
    }

    private fun pick(vararg lines: String) = lines.random()
}
