package com.example.deskpal.character

import android.view.View

/** Body motion + facial emotion. Live2D adapters map these to motion groups / expressions. */
enum class CharState { STAND, WALK, SLEEP, TALK, HAPPY, SAD, SURPRISED }

/**
 * The only thing the rest of the app knows about the character.
 * Implement this with a Live2D GLSurfaceView to swap out the placeholder.
 */
interface CharacterView {
    val view: View
    fun setState(state: CharState)
    fun setFacingLeft(left: Boolean)
    /** 0f (closed) .. 1f (wide open); drives lip sync while speaking. */
    fun setMouthOpen(amount: Float)
    /** Free any native resources. */
    fun release() {}
}
