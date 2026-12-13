package com.example.deskpal.character

import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import kotlin.random.Random

/**
 * Autonomous "life": wander along the screen bottom, stand around, fall asleep when ignored.
 * Touch / chat should call [poke] (wake + reset) and toggle [paused].
 */
class IdleBehavior(private val host: Host) {
    interface Host {
        /** Move the window by dx pixels. Return false if it hit a screen edge. */
        fun walk(dxPx: Int): Boolean
        fun setState(state: CharState)
        fun setFacingLeft(left: Boolean)
    }

    var paused = false
    var speedPx = 4
    var sleepAfterMs = 90_000L

    private val handler = Handler(Looper.getMainLooper())
    private var current = CharState.STAND
    private var dir = 1
    private var nextDecisionAt = 0L
    private var lastInteraction = SystemClock.uptimeMillis()

    private val tick = object : Runnable {
        override fun run() { step(); handler.postDelayed(this, 50) }
    }

    fun start() { handler.post(tick) }
    fun stop() { handler.removeCallbacks(tick) }

    fun poke() {
        val now = SystemClock.uptimeMillis()
        lastInteraction = now
        nextDecisionAt = now + 1500
        enter(CharState.STAND)
    }

    private fun enter(s: CharState) { current = s; host.setState(s) }

    private fun step() {
        val now = SystemClock.uptimeMillis()
        if (paused) { lastInteraction = now; return }
        if (current == CharState.SLEEP) return           // only poke() wakes us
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
}
