package com.streamfetch.app

import android.annotation.SuppressLint
import android.app.DownloadManager
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.net.Uri
import android.os.Bundle
import android.os.Environment
import android.view.Gravity
import android.webkit.URLUtil
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.net.HttpURLConnection
import java.net.URL

class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView
    private lateinit var splashText: TextView
    private val appUrl = "http://127.0.0.1:5050"
    private var pendingSharedUrl: String? = null
    private var serverReady = false

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val root = FrameLayout(this).apply {
            setBackgroundColor(Color.parseColor("#0b0d12"))
        }

        webView = WebView(this)
        splashText = TextView(this).apply {
            text = "Starting StreamFetch..."
            setTextColor(Color.WHITE)
            textSize = 18f
            gravity = Gravity.CENTER
        }

        root.addView(webView)
        root.addView(splashText)
        setContentView(root)

        webView.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = true
            useWideViewPort = true
            loadWithOverviewMode = true
        }

        webView.webChromeClient = WebChromeClient()
        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                return false
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                splashText.visibility = android.view.View.GONE
            }
        }

        webView.setDownloadListener { url, userAgent, contentDisposition, mimeType, _ ->
            try {
                val request = DownloadManager.Request(Uri.parse(url))
                val filename = URLUtil.guessFileName(url, contentDisposition, mimeType)
                request.setMimeType(mimeType)
                request.addRequestHeader("User-Agent", userAgent)
                request.setTitle(filename)
                request.setDescription("Downloading from StreamFetch...")
                request.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                request.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, filename)

                val dm = getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager
                dm.enqueue(request)
                Toast.makeText(this, "Downloading $filename...", Toast.LENGTH_SHORT).show()
            } catch (e: Exception) {
                Toast.makeText(this, "Download error: ${e.message}", Toast.LENGTH_LONG).show()
            }
        }

        pendingSharedUrl = extractUrlFromIntent(intent)
        startEmbeddedServer()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        val url = extractUrlFromIntent(intent)
        if (url != null) {
            pendingSharedUrl = url
            if (serverReady) {
                webView.loadUrl("$appUrl/?url=${Uri.encode(url)}")
                pendingSharedUrl = null
            }
        }
    }

    private fun extractUrlFromIntent(intent: Intent?): String? {
        if (intent?.action != Intent.ACTION_SEND) return null
        val text = intent.getStringExtra(Intent.EXTRA_TEXT) ?: return null
        val match = Regex("https?://\\S+").find(text)
        return match?.value
    }

    private fun startEmbeddedServer() {
        Thread {
            if (!Python.isStarted()) {
                Python.start(AndroidPlatform(this))
            }
            val py = Python.getInstance()
            // Start Flask server in a daemon thread inside Python
            Thread {
                try {
                    val mod = py.getModule("android_entry")
                    mod.callAttr("start_server", filesDir.absolutePath)
                } catch (e: Exception) {
                    runOnUiThread {
                        splashText.text = "Server error: ${e.message}"
                    }
                }
            }.start()

            // Wait until Flask is listening on 127.0.0.1:5050
            repeat(30) {
                try {
                    val conn = URL(appUrl).openConnection() as HttpURLConnection
                    conn.connectTimeout = 400
                    conn.readTimeout = 400
                    if (conn.responseCode == 200) {
                        serverReady = true
                        val target = pendingSharedUrl?.let { "$appUrl/?url=${Uri.encode(it)}" } ?: appUrl
                        pendingSharedUrl = null
                        runOnUiThread { webView.loadUrl(target) }
                        return@Thread
                    }
                } catch (_: Exception) {
                }
                Thread.sleep(250)
            }
        }.start()
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (webView.canGoBack()) {
            webView.goBack()
        } else {
            super.onBackPressed()
        }
    }
}
