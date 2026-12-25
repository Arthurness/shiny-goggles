package com.arthurcorp.iris

import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper

class DatabaseHelper(context: Context) : SQLiteOpenHelper(context, IRIS_DB_NAME, null, IRIS_DB_VERSION) {

    companion object {
        private const val IRIS_DB_NAME = "iris_tasks.db"
        private const val IRIS_DB_VERSION = 1

        const val TABLE_TASKS = "tasks"
        const val COL_ID = "id"
        const val COL_AGENT = "agent"
        const val COL_PROMPT = "prompt"
        const val COL_PRIORITY = "priority"
        const val COL_CONTEXT_ID = "context_id"
        const val COL_STATUS = "status"
        const val COL_RESULT = "result"
        const val COL_ERROR = "error"
        const val COL_CREATED = "created"
        const val COL_STARTED = "started"
        const val COL_COMPLETED = "completed"
    }

    private const val CREATE_TABLE_TASKS = """
        CREATE TABLE $TABLE_TASKS (
            $COL_ID TEXT PRIMARY KEY,
            $COL_AGENT TEXT NOT NULL,
            $COL_PROMPT TEXT NOT NULL,
            $COL_PRIORITY TEXT DEFAULT 'normal',
            $COL_CONTEXT_ID TEXT,
            $COL_STATUS TEXT NOT NULL DEFAULT 'queued',
            $COL_RESULT TEXT,
            $COL_ERROR TEXT,
            $COL_CREATED TEXT NOT NULL,
            $COL_STARTED TEXT,
            $COL_COMPLETED TEXT
        )
    """

    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL(CREATE_TABLE_TASKS)
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) {
        db.execSQL("DROP TABLE IF EXISTS $TABLE_TASKS")
        onCreate(db)
    }
}
