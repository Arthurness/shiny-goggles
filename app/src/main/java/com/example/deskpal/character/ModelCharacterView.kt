package com.example.deskpal.character

import android.content.Context
import android.view.Choreographer
import android.view.TextureView
import android.view.View
import android.widget.FrameLayout
import com.example.deskpal.CrashLog
import com.google.android.filament.Engine
import com.google.android.filament.EntityManager
import com.google.android.filament.IndirectLight
import com.google.android.filament.LightManager
import com.google.android.filament.android.UiHelper
import com.google.android.filament.utils.ModelViewer
import com.google.android.filament.utils.Utils
import java.io.File
import java.nio.ByteBuffer
import kotlin.math.cos
import kotlin.math.sin

/**
 * Renders a .glb 3D character with Filament and plays its built-in animations.
 * Faces the camera when standing and turns sideways when walking.
 */
class ModelCharacterView(
    context: Context,
    glb: File,
    private val mapping: Map<CharState, String>,
    private val yawOffset: Float,
    private val pitchOffset: Float = 0f,
) : FrameLayout(context), CharacterView {

    companion object { init { Utils.init() } }

    override val view: View get() = this

    private val choreographer = Choreographer.getInstance()
    private val textureView = TextureView(context)
    private val modelViewer: ModelViewer
    private var state = CharState.STAND
    private var facingLeft = false
    private var yaw = yawOffset
    private var animNames: List<String> = emptyList()
    private var animIndex = -1
    private var animStartNs = System.nanoTime()
    private var cx = 0f
    private var cy = 0f
    private var cz = 0f
    private var scale = 1f

    init {
        addView(textureView, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT))
        val ui = UiHelper(UiHelper.ContextErrorPolicy.DONT_CHECK)
        ui.isOpaque = false
        modelViewer = ModelViewer(textureView, Engine.create(), ui)

        // See-through background so only the character shows over other apps.
        modelViewer.view.blendMode = com.google.android.filament.View.BlendMode.TRANSLUCENT
        modelViewer.scene.skybox = null
        modelViewer.renderer.clearOptions = modelViewer.renderer.clearOptions.apply { clear = true }

        // Soft light from the front plus even ambient light so the character isn't dark.
        val engine = modelViewer.engine
        val sun = EntityManager.get().create()
        LightManager.Builder(LightManager.Type.DIRECTIONAL)
            .color(1f, 1f, 1f).intensity(50_000f).direction(0f, -0.25f, -0.97f)
            .build(engine, sun)
        modelViewer.scene.addEntity(sun)
        modelViewer.scene.indirectLight = IndirectLight.Builder()
            .irradiance(1, floatArrayOf(0.9f, 0.9f, 0.9f)).intensity(30_000f).build(engine)

        val bytes = glb.readBytes()
        val buf = ByteBuffer.allocateDirect(bytes.size)
        buf.put(bytes)
        buf.rewind()
        modelViewer.loadModelGlb(buf)
        val asset = modelViewer.asset ?: throw IllegalStateException("Could not read the 3D model")

        val box = asset.boundingBox
        cx = box.center[0]; cy = box.center[1]; cz = box.center[2]
        val maxExtent = 2f * maxOf(box.halfExtent[0], box.halfExtent[1], box.halfExtent[2])
        scale = if (maxExtent > 0f) 1.9f / maxExtent else 1f

        val an = modelViewer.animator
        animNames = if (an == null) emptyList() else (0 until an.animationCount).map { an.getAnimationName(it) }
        pickAnimation()
    }

    private fun pickAnimation() {
        val i = AnimMapping.resolve(state, animNames, mapping)
        if (i != animIndex) { animIndex = i; animStartNs = System.nanoTime() }
    }

    /** transform = translate(0,0,-4) * rotateY(yaw) * scale * translate(-center), column-major. */
    private fun applyTransform() {
        val asset = modelViewer.asset ?: return
        val tm = modelViewer.engine.transformManager
        val r = Math.toRadians(yaw.toDouble())
        val c = cos(r).toFloat()
        val s = sin(r).toFloat()
        val p = Math.toRadians(pitchOffset.toDouble())
        val cp = cos(p).toFloat()
        val sp = sin(p).toFloat()
        val k = scale
        // Rotation R = RotY(yaw) * RotX(pitch); pitch fixes models saved with the wrong "up" axis.
        val r00 = c;  val r01 = s * sp;  val r02 = s * cp
        val r10 = 0f; val r11 = cp;      val r12 = -sp
        val r20 = -s; val r21 = c * sp;  val r22 = c * cp
        val m = floatArrayOf(
            k * r00, k * r10, k * r20, 0f,
            k * r01, k * r11, k * r21, 0f,
            k * r02, k * r12, k * r22, 0f,
            -k * (r00 * cx + r01 * cy + r02 * cz),
            -k * (r10 * cx + r11 * cy + r12 * cz),
            -k * (r20 * cx + r21 * cy + r22 * cz) - 4f,
            1f,
        )
        tm.setTransform(tm.getInstance(asset.root), m)
    }

    private val frame = object : Choreographer.FrameCallback {
        override fun doFrame(frameTimeNanos: Long) {
            choreographer.postFrameCallback(this)
            try {
                val an = modelViewer.animator
                if (an != null && animIndex >= 0 && animIndex < an.animationCount) {
                    val dur = an.getAnimationDuration(animIndex)
                    val t = maxOf(0f, (frameTimeNanos - animStartNs) / 1_000_000_000f)
                    an.applyAnimation(animIndex, if (dur > 0f) t % dur else 0f)
                    an.updateBoneMatrices()
                }
                val target = yawOffset + if (state == CharState.WALK) (if (facingLeft) -90f else 90f) else 0f
                yaw += (target - yaw) * 0.15f
                applyTransform()
                modelViewer.render(frameTimeNanos)
            } catch (t: Throwable) {
                choreographer.removeFrameCallback(this)
                CrashLog.record(context, t)
            }
        }
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        choreographer.postFrameCallback(frame)
    }

    override fun onDetachedFromWindow() {
        choreographer.removeFrameCallback(frame)
        super.onDetachedFromWindow()
    }

    override fun setState(state: CharState) { this.state = state; pickAnimation() }
    override fun setFacingLeft(left: Boolean) { facingLeft = left }
    override fun setMouthOpen(amount: Float) { /* 3D models animate their own mouths */ }

    override fun release() {
        choreographer.removeFrameCallback(frame)
        runCatching { modelViewer.destroyModel() }
    }
}
