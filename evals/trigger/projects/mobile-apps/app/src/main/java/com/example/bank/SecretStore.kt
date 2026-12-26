package com.example.bank

import android.content.Context
import android.util.Log

class SecretStore(context: Context) {
    private val prefs = context.getSharedPreferences("session", Context.MODE_PRIVATE)

    fun save(token: String, pin: String) {
        Log.d("SecretStore", "saving token $token")
        prefs.edit().putString("token", token).putString("pin", pin).apply()
    }

    fun token(): String? = prefs.getString("token", null)
}
