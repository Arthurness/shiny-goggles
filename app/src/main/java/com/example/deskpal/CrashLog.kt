package com.example.deskpal

import android.content.Context
import java.io.PrintWriter
import java.io.StringWriter
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Saves the last crash/error so it can be read inside the app (no computer or logcat needed). */
object CrashLog {
    private var installed = false

    fun install(ctx: Context) {
        if (installed) return
        installed = true
        val app = ctx.applicationContext
        val previous = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { t, e ->
            record(app, e)
            previous?.uncaughtException(t, e)
        }
    }

    fun record(ctx: Context, e: Throwable) {
        val sw = StringWriter()
        e.printStackTrace(PrintWriter(sw))
        val stamp = SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).format(Date())
        val text = "$stamp\n$sw".take(6000)
        ctx.applicationContext.getSharedPreferences("deskpal", Context.MODE_PRIVATE)
            .edit().putString("lastCrash", text).commit()
    }

    fun last(ctx: Context): String =
        ctx.getSharedPreferences("deskpal", Context.MODE_PRIVATE).getString("lastCrash", "") ?: ""

    fun clear(ctx: Context) {
        ctx.getSharedPreferences("deskpal", Context.MODE_PRIVATE).edit().remove("lastCrash").apply()
    }
}
