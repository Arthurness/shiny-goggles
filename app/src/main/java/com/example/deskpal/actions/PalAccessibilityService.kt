package com.example.deskpal.actions

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.content.Intent
import android.graphics.Path
import android.os.Build
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo

/**
 * "Full control" hands. Only ever called by OverlayService in response to something the user asked
 * for, and it refuses to touch Android's installer / permission dialogs.
 */
class PalAccessibilityService : AccessibilityService() {

    companion object {
        @Volatile var instance: PalAccessibilityService? = null

        private val blockedPackages = setOf(
            "com.android.packageinstaller",
            "com.google.android.packageinstaller",
            "com.android.permissioncontroller",
            "com.google.android.permissioncontroller",
        )
    }

    override fun onServiceConnected() { instance = this }

    override fun onUnbind(intent: Intent?): Boolean {
        instance = null
        return super.onUnbind(intent)
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {}
    override fun onInterrupt() {}

    private fun activePackage(): String? = rootInActiveWindow?.packageName?.toString()
    private fun isBlocked() = activePackage() in blockedPackages

    fun home() = performGlobalAction(GLOBAL_ACTION_HOME)
    fun back() = performGlobalAction(GLOBAL_ACTION_BACK)
    fun recents() = performGlobalAction(GLOBAL_ACTION_RECENTS)
    fun notifications() = performGlobalAction(GLOBAL_ACTION_NOTIFICATIONS)

    fun screenshot(): Boolean =
        Build.VERSION.SDK_INT >= 28 && performGlobalAction(GLOBAL_ACTION_TAKE_SCREENSHOT)

    fun scroll(down: Boolean): Boolean {
        if (isBlocked()) return false
        val dm = resources.displayMetrics
        val x = dm.widthPixels / 2f
        val from = dm.heightPixels * (if (down) 0.7f else 0.3f)
        val to = dm.heightPixels * (if (down) 0.3f else 0.7f)
        val path = Path().apply { moveTo(x, from); lineTo(x, to) }
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, 300))
            .build()
        return dispatchGesture(gesture, null, null)
    }

    /** Text visible on screen, for "what's on my screen?". Password fields are not exposed by Android. */
    fun screenText(max: Int = 1500): String {
        if (isBlocked()) return ""
        val out = mutableListOf<String>()
        collect(rootInActiveWindow, out)
        return out.joinToString(" | ").take(max)
    }

    private fun collect(n: AccessibilityNodeInfo?, out: MutableList<String>) {
        if (n == null || out.size > 80) return
        if (n.isVisibleToUser) {
            val t = n.text?.toString()
            val d = n.contentDescription?.toString()
            if (!t.isNullOrBlank()) out += t else if (!d.isNullOrBlank()) out += d
        }
        for (i in 0 until n.childCount) collect(n.getChild(i), out)
    }

    fun tapText(text: String): Boolean {
        if (text.isBlank() || isBlocked()) return false
        val root = rootInActiveWindow ?: return false
        val match = root.findAccessibilityNodeInfosByText(text).firstOrNull { it.isVisibleToUser } ?: return false
        var node: AccessibilityNodeInfo? = match
        while (node != null && !node.isClickable) node = node.parent
        return node?.performAction(AccessibilityNodeInfo.ACTION_CLICK) ?: false
    }
}
