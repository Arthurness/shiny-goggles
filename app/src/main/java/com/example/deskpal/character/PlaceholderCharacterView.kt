package com.example.deskpal.character

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.os.SystemClock
import android.view.View
import kotlin.math.sin

/** A canvas-drawn blob so the app runs before you have a Live2D model. */
class PlaceholderCharacterView(context: Context) : View(context), CharacterView {
    override val view: View get() = this

    private var state = CharState.STAND
    private var facingLeft = false
    private var mouth = 0f
    private val t0 = SystemClock.uptimeMillis()

    private val bodyPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFFFFC1D6.toInt() }
    private val earPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFFFF9FBE.toInt() }
    private val hairPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFF7A4B8C.toInt() }
    private var look = 0   // 0 = cat ears, 1 = spiky short hair, 2 = long hair
    private val blush = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0x55FF6F91 }
    private val fill = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFF333333.toInt() }
    private val line = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFF333333.toInt(); style = Paint.Style.STROKE; strokeCap = Paint.Cap.ROUND
    }
    private val zPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFF5577AA.toInt() }

    fun setBodyColor(c: Int) {
        bodyPaint.color = c
        val hsv = FloatArray(3)
        Color.colorToHSV(c, hsv)
        hsv[2] *= 0.85f
        earPaint.color = Color.HSVToColor(hsv)
        invalidate()
    }

    fun setLook(look: Int, hairColor: Int) {
        this.look = look
        hairPaint.color = hairColor
        invalidate()
    }

    override fun setState(state: CharState) { this.state = state; invalidate() }
    override fun setFacingLeft(left: Boolean) { facingLeft = left; invalidate() }
    override fun setMouthOpen(amount: Float) { mouth = amount.coerceIn(0f, 1f); invalidate() }

    override fun onDraw(c: Canvas) {
        val w = width.toFloat(); val h = height.toFloat()
        val t = (SystemClock.uptimeMillis() - t0) / 1000f
        line.strokeWidth = w * 0.025f

        val bob = when (state) {
            CharState.WALK -> sin(t * 12f) * h * 0.02f
            CharState.SLEEP -> sin(t * 1.5f) * h * 0.008f
            else -> sin(t * 2.5f) * h * 0.012f
        }

        c.save()
        if (facingLeft) c.scale(-1f, 1f, w / 2, h / 2)

        // legs
        val swing = if (state == CharState.WALK) sin(t * 12f) * w * 0.06f else 0f
        c.drawLine(w * 0.38f, h * 0.84f, w * 0.38f + swing, h * 0.97f, line)
        c.drawLine(w * 0.62f, h * 0.84f, w * 0.62f - swing, h * 0.97f, line)

        // long hair behind the head
        if (look == 2) c.drawOval(RectF(w * 0.10f, h * 0.13f + bob, w * 0.90f, h * 0.93f + bob), hairPaint)

        // ears
        for (side in if (look == 0) listOf(-1, 1) else emptyList<Int>()) {
            val ex = w / 2 + side * w * 0.25f
            val p = Path().apply {
                moveTo(ex - w * 0.09f, h * 0.24f + bob)
                lineTo(ex + side * w * 0.04f, h * 0.06f + bob)
                lineTo(ex + w * 0.09f, h * 0.24f + bob)
                close()
            }
            c.drawPath(p, earPaint)
        }

        // body
        c.drawOval(RectF(w * 0.15f, h * 0.17f + bob, w * 0.85f, h * 0.86f + bob), bodyPaint)

        // hair cap / bangs and spikes
        if (look != 0) {
            c.drawArc(RectF(w * 0.15f, h * 0.17f + bob, w * 0.85f, h * 0.52f + bob), 180f, 180f, true, hairPaint)
        }
        if (look == 1) {
            for (i in 0..4) {
                val x0 = w * 0.2f + i * w * 0.12f
                val tip = h * 0.09f + (i % 2) * h * 0.03f + bob
                val p = Path().apply {
                    moveTo(x0, h * 0.27f + bob)
                    lineTo(x0 + w * 0.06f, tip)
                    lineTo(x0 + w * 0.12f, h * 0.27f + bob)
                    close()
                }
                c.drawPath(p, hairPaint)
            }
        }

        // face
        val ey = h * 0.47f + bob
        val blinking = (t % 4f) < 0.15f
        for (ex in listOf(w * 0.36f, w * 0.64f)) {
            when {
                state == CharState.SLEEP || blinking ->
                    c.drawLine(ex - w * 0.04f, ey, ex + w * 0.04f, ey, line)
                state == CharState.HAPPY ->
                    c.drawArc(RectF(ex - w * 0.05f, ey - w * 0.04f, ex + w * 0.05f, ey + w * 0.06f), 200f, 140f, false, line)
                state == CharState.SURPRISED -> c.drawCircle(ex, ey, w * 0.06f, fill)
                state == CharState.SAD -> c.drawCircle(ex, ey + h * 0.01f, w * 0.035f, fill)
                else -> c.drawCircle(ex, ey, w * 0.045f, fill)
            }
            c.drawCircle(ex + (if (ex < w / 2) -1 else 1) * w * 0.08f, ey + h * 0.07f, w * 0.05f, blush)
        }

        val mx = w / 2; val my = h * 0.6f + bob
        when {
            mouth > 0.05f ->
                c.drawOval(RectF(mx - w * 0.05f, my - h * 0.01f, mx + w * 0.05f, my + mouth * h * 0.09f), fill)
            state == CharState.HAPPY || state == CharState.TALK ->
                c.drawArc(RectF(mx - w * 0.06f, my - w * 0.04f, mx + w * 0.06f, my + w * 0.04f), 20f, 140f, false, line)
            state == CharState.SAD ->
                c.drawArc(RectF(mx - w * 0.05f, my, mx + w * 0.05f, my + w * 0.08f), 200f, 140f, false, line)
            state == CharState.SURPRISED -> c.drawCircle(mx, my + h * 0.02f, w * 0.03f, line)
            else -> c.drawLine(mx - w * 0.03f, my, mx + w * 0.03f, my, line)
        }
        c.restore()

        if (state == CharState.SLEEP) {
            zPaint.textSize = w * 0.16f
            val f = (t % 3f) / 3f
            c.drawText("z", w * 0.72f, h * 0.2f - f * h * 0.12f, zPaint)
            zPaint.textSize = w * 0.11f
            c.drawText("z", w * 0.84f, h * 0.12f - f * h * 0.08f, zPaint)
        }

        postInvalidateDelayed(33)
    }
}
