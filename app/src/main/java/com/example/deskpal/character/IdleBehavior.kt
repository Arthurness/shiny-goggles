package com.example.deskpal.character

import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import kotlin.math.abs
import kotlin.random.Random

/**
 * Autonomous "life": wander along the screen bottom, stand around, fall asleep when ignored.
 * Also obeys direct commands ([command]) such as go left / stop / come here.
 * Touch / chat should call [poke] (wake + reset) and toggle [paused].
 */
class IdleBehavior(private val host: Host) {
    interface Host {
        /** Move the window by dx pixels. Return false if it hit a screen edge. */
        fun walk(dxPx: Int): Boolean
        fun setState(state: CharState)
        fun setFacingLeft(left: Boolean)
        /** Horizontal position, 0f = left edge, 1f = right edge. */
        fun positionFraction(): Float
    }

    enum class Cmd { NONE, LEFT, RIGHT, STOP, CENTER }

    var paused = false
    var speedPx = 4
    var sleepAfterMs = 90_000L

    private val handler = Handler(Looper.getMainLooper())
    private var current = CharState.STAND
    private var dir = 1
    private var nextDecisionAt = 0L
    private var lastInteraction = SystemClock.uptimeMillis()
    private var cmd = Cmd.NONE
    private var cmdUntil = 0L

    private val tick = object : Runnable {
        override fun run() { step(); handler.postDelayed(this, 50) }
    }

    fun start() { handler.post(tick) }
    fun stop() { handler.removeCallbacks(tick) }

    fun poke() {
        val now = SystemClock.uptimeMillis()
        lastInteraction = now
        nextDecisionAt = now + 1500
        cmd = Cmd.NONE
        enter(CharState.STAND)
    }

    /** Re-apply the current body state (call after an emotion pose ends). */
    fun refresh() { host.setState(current) }

    fun command(c: Cmd, holdMs: Long = 20_000) {
        val now = SystemClock.uptimeMillis()
        cmd = c
        cmdUntil = now + holdMs
        lastInteraction = now
        if (current == CharState.SLEEP) enter(CharState.STAND)
    }

    fun sleepNow() { cmd = Cmd.NONE; enter(CharState.SLEEP) }

    private fun enter(s: CharState) { current = s; host.setState(s) }

    private fun step() {
        val now = SystemClock.uptimeMillis()
        if (paused) { lastInteraction = now; return }

        if (cmd != Cmd.NONE) {
            if (now >= cmdUntil) { cmd = Cmd.NONE; nextDecisionAt = now + 1500 }
            else { runCommand(); lastInteraction = now; return }
        }

        if (current == CharState.SLEEP) return           // only poke()/command() wake us
        if (now - lastInteraction > sleepAfterMs) { enter(CharState.SLEEP); return }

        if (now >= nextDecisionAt) {
            if (Random.nextInt(10) < 4) {
                enter(CharState.STAND)
                nextDecisionAt = now + Random.nextLong(2_000, 6_000)
            } else {
                dir = if (Random.nextBoolean()) 1 else -1
                host.setFacingLeft(dir < 0)
                enter(CharState.WALK)
                nextDecisionAt = now + Random.nextLong(2_000, 7_000)
            }
        }
        if (current == CharState.WALK && !host.walk(dir * speedPx)) {
            dir = -dir
            host.setFacingLeft(dir < 0)
        }
    }

    private fun runCommand() {
        val speed = speedPx + 2
        when (cmd) {
            Cmd.LEFT, Cmd.RIGHT -> {
                dir = if (cmd == Cmd.LEFT) -1 else 1
                host.setFacingLeft(dir < 0)
                if (host.walk(dir * speed)) { if (current != CharState.WALK) enter(CharState.WALK) }
                else if (current != CharState.STAND) enter(CharState.STAND)   // reached the edge
            }
            Cmd.CENTER -> {
                val f = host.positionFraction()
                if (abs(f - 0.5f) < 0.03f) {
                    if (current != CharState.STAND) enter(CharState.STAND)
                } else {
                    dir = if (f < 0.5f) 1 else -1
                    host.setFacingLeft(dir < 0)
                    host.walk(dir * speed)
                    if (current != CharState.WALK) enter(CharState.WALK)
                }
            }
            Cmd.STOP -> if (current != CharState.STAND) enter(CharState.STAND)
            Cmd.NONE -> {}
        }
    }
}
