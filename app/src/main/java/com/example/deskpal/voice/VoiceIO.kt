package com.example.deskpal.voice

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import java.util.Locale
import java.util.UUID
import kotlin.random.Random

/** Speech-to-text and text-to-speech. Must be created and used on the main thread. */
class VoiceIO(private val ctx: Context, private val onMouth: (Float) -> Unit) {
    private val main = Handler(Looper.getMainLooper())
    private var tts: TextToSpeech? = null
    private var ttsReady = false
    private var recognizer: SpeechRecognizer? = null
    private var flapping = false
    private var gender = ""
    private var pitch = 1f
    private var rate = 1f

    private val flap = object : Runnable {
        override fun run() {
            if (!flapping) return
            onMouth(Random.nextFloat())
            main.postDelayed(this, 110)
        }
    }

    init {
        tts = TextToSpeech(ctx) { status ->
            ttsReady = status == TextToSpeech.SUCCESS
            if (ttsReady) tts?.language = Locale.getDefault()
        }
    }

    /** Pitch/rate 0.5..2.0. Gender text ("girl", "boy", ...) is used to prefer a matching voice. */
    fun configure(gender: String, pitch: Float, rate: Float) {
        this.gender = gender.lowercase()
        this.pitch = pitch
        this.rate = rate
    }

    private fun applyVoice(engine: TextToSpeech) {
        engine.setPitch(pitch)
        engine.setSpeechRate(rate)
        val wantFemale = listOf("girl", "female", "woman", "she").any { gender.contains(it) }
        val wantMale = !wantFemale && listOf("boy", "male", "man", "he ").any { (gender + " ").contains(it) }
        if (!wantFemale && !wantMale) return
        val lang = Locale.getDefault().language
        try {
            val match = engine.voices?.firstOrNull { v ->
                val n = v.name.lowercase()
                v.locale.language == lang && !v.isNetworkConnectionRequired &&
                    (if (wantFemale) n.contains("female") else (n.contains("male") && !n.contains("female")))
            }
            if (match != null) engine.voice = match
        } catch (e: Exception) { /* keep the default voice */ }
    }

    private fun startFlap() { flapping = true; main.post(flap) }
    private fun stopFlap() { flapping = false; main.removeCallbacks(flap); onMouth(0f) }

    fun speak(text: String, finished: () -> Unit) {
        val engine = tts
        if (!ttsReady || engine == null) {
            // No voice available: keep the bubble up for a readable time, flap the mouth meanwhile.
            startFlap()
            main.postDelayed({ stopFlap(); finished() }, (text.length * 60L).coerceIn(1500, 8000))
            return
        }
        applyVoice(engine)
        engine.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
            override fun onStart(utteranceId: String?) { main.post { startFlap() } }
            override fun onDone(utteranceId: String?) { main.post { stopFlap(); finished() } }
            @Deprecated("Deprecated in Java")
            override fun onError(utteranceId: String?) { main.post { stopFlap(); finished() } }
        })
        engine.speak(text, TextToSpeech.QUEUE_FLUSH, null, UUID.randomUUID().toString())
    }

    fun stopSpeaking() { tts?.stop(); stopFlap() }

    fun listen(onResult: (String) -> Unit, onFail: (String) -> Unit) {
        if (!SpeechRecognizer.isRecognitionAvailable(ctx)) {
            onFail("Speech recognition isn't available on this device.")
            return
        }
        stopSpeaking()
        recognizer?.destroy()
        val r = SpeechRecognizer.createSpeechRecognizer(ctx)
        recognizer = r
        r.setRecognitionListener(object : RecognitionListener {
            override fun onResults(results: Bundle?) {
                val text = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()
                if (text.isNullOrBlank()) onFail("I didn't catch that.") else onResult(text)
            }
            override fun onError(error: Int) { onFail("I didn't catch that.") }
            override fun onReadyForSpeech(params: Bundle?) {}
            override fun onBeginningOfSpeech() {}
            override fun onRmsChanged(rmsdB: Float) {}
            override fun onBufferReceived(buffer: ByteArray?) {}
            override fun onEndOfSpeech() {}
            override fun onPartialResults(partialResults: Bundle?) {}
            override fun onEvent(eventType: Int, params: Bundle?) {}
        })
        r.startListening(
            Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
        )
    }

    fun shutdown() {
        stopFlap()
        recognizer?.destroy()
        tts?.shutdown()
    }
}
