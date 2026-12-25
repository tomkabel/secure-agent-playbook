package com.example.bank

import androidx.biometric.BiometricPrompt
import androidx.core.content.ContextCompat
import androidx.fragment.app.FragmentActivity

fun biometricLogin(activity: FragmentActivity, store: SecretStore, onDone: (String?) -> Unit) {
    val prompt = BiometricPrompt(activity, ContextCompat.getMainExecutor(activity),
        object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) {
                onDone(store.token())
            }
        })
    val info = BiometricPrompt.PromptInfo.Builder()
        .setTitle("Sign in").setNegativeButtonText("Use PIN").build()
    prompt.authenticate(info)
}
