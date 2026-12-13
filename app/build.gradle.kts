plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.example.deskpal"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.example.deskpal"
        minSdk = 26
        targetSdk = 34
        versionCode = 1
        versionName = "0.1"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
    // On-device LLM (optional backend). Bump to the latest tasks-genai release if sync fails.
    implementation("com.google.mediapipe:tasks-genai:0.10.24")
}
