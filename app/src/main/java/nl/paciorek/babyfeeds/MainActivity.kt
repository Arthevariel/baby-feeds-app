package nl.paciorek.babyfeeds

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.View
import android.webkit.CookieManager
import android.webkit.JavascriptInterface
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout
import kotlin.concurrent.thread

class MainActivity : Activity() {

    private lateinit var web: WebView
    private lateinit var swipe: SwipeRefreshLayout
    private lateinit var prefs: Prefs
    private lateinit var updater: Updater
    private val main = Handler(Looper.getMainLooper())

    private lateinit var store: PageStore
    @Volatile private var onScreen: PageStore.Copy? = null // the stored version the page comes from; null = straight from the add-on
    @Volatile private var link = "connecting"              // what the page is told: "connecting", "online" or "failed"
    private var session: String? = null
    private var sessionAt = 0L
    @Volatile private var loadedConfig = "" // reload when settings change
    private var pageBase = ""          // add-on address the page was loaded from
    private var loading = false        // connecting right now
    private var pulling = false        // pulled down: reload the page with the newest version
    private var resumed = false
    private var showingMessage = false // the "Connecting…" / error card is on screen
    private var target: String? = null // screen a notification or the widget asked for
    private var targetAt = 0L

    // Ingress sessions expire without a heartbeat; the HA frontend pings every minute too.
    private val keepAlive = object : Runnable {
        override fun run() {
            val s = session
            if (prefs.mode == "ha" && s != null) {
                thread {
                    val ok = HaSession(prefs.haUrl, prefs.haToken).validate(s)
                    main.post {
                        if (s != session) return@post // replaced in the meantime
                        if (ok) { sessionAt = System.currentTimeMillis(); store.keepSession(s) }
                        else if (resumed) { store.dropSession(); connect() }
                    }
                }
            }
            main.postDelayed(this, 60_000)
        }
    }

    private val retry = Runnable { if (resumed && link == "failed") connect() }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prefs = Prefs(this)
        store = PageStore(this)
        updater = Updater(this)
        web = WebView(this).apply {
            setBackgroundColor(Color.parseColor("#f6f1ea"))
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE
            settings.cacheMode = WebSettings.LOAD_DEFAULT
            webChromeClient = WebChromeClient()
            webViewClient = Client()
            addJavascriptInterface(Bridge(), "BabyApp")
        }
        CookieManager.getInstance().setAcceptCookie(true)
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, true)
        // Pull the page down (when it's scrolled to the top) to reload the newest version from the add-on.
        swipe = SwipeRefreshLayout(this).apply {
            addView(web)
            setColorSchemeColors(Color.parseColor("#d9713c"))
            setOnChildScrollUpCallback { _, _ -> web.scrollY > 0 }
            setOnRefreshListener { pullRefresh() }
        }
        setContentView(swipe)
        // Not when Android rebuilds the app or it's reopened from the recent apps: that tap was handled long ago.
        if (savedInstanceState == null && intent.flags and Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY == 0) readTarget(intent)

        // Feed reminders: start the background check, and ask once for permission to show notifications.
        if (prefs.isConfigured) ReminderWorker.schedule(this)
        if (android.os.Build.VERSION.SDK_INT >= 33 && prefs.remindersOn && !prefs.askedNotifications &&
            checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) != android.content.pm.PackageManager.PERMISSION_GRANTED) {
            prefs.askedNotifications = true
            requestPermissions(arrayOf(android.Manifest.permission.POST_NOTIFICATIONS), 7)
        }
    }

    override fun onResume() {
        super.onResume()
        resumed = true
        if (!prefs.isConfigured) {
            startActivity(Intent(this, SettingsActivity::class.java))
            return
        }
        val config = configKey()
        val stale = prefs.mode == "ha" && System.currentTimeMillis() - sessionAt > 5 * 60_000
        if (config != loadedConfig) ReminderWorker.schedule(this)
        if (config != loadedConfig || (showingMessage && !loading)) load()
        else {
            if (stale || link == "failed") connect()
            openTarget()
        }
        main.removeCallbacks(keepAlive)
        main.postDelayed(keepAlive, 60_000)
        updater.resumePendingInstall()
        updater.checkIfDue()
    }

    override fun onNewIntent(intent: Intent) { // onResume follows and opens it
        super.onNewIntent(intent)
        readTarget(intent)
    }

    private fun readTarget(intent: Intent) {
        // Only plain names: other apps can start this screen too, and this ends up in the page.
        target = intent.getStringExtra(OPEN)?.takeIf { TARGET.matches(it) } ?: return
        targetAt = System.currentTimeMillis()
    }

    /** Tell the page which screen to show; if it isn't there yet, this runs again when it has loaded. */
    private fun openTarget() {
        val t = target ?: return
        if (System.currentTimeMillis() - targetAt > 2 * 60_000) { target = null; return } // took too long, would only surprise
        if (showingMessage) return
        // A page that knows about the connection waits for it by itself; an older one is told once there is one.
        val ready = if (loading) "window.babyOpen&&window.babyLink" else "window.babyOpen"
        web.evaluateJavascript("(function(){if(!($ready))return false;window.babyOpen('$t');return true})()") { done ->
            if (done == "true" && target == t) target = null
        }
    }

    override fun onPause() {
        super.onPause()
        resumed = false
        main.removeCallbacks(keepAlive)
        main.removeCallbacks(retry)
    }

    /** Back steps back inside the page when it can; otherwise it leaves the app (like the home button). */
    @Deprecated("Back navigation inside the app")
    override fun onBackPressed() {
        // The page decides first (closes a window, leaves a settings page, goes back to Today); older pages: just the window.
        val js = "(function(){if(window.babyBack)return !!window.babyBack();var s=document.getElementById('sheet');if(s&&s.classList.contains('on')){" +
            "s.classList.remove('on');var c=document.getElementById('scrim');if(c)c.classList.remove('on');return true}return false})()"
        web.evaluateJavascript(js) { handled -> if (handled != "true") moveTaskToBack(true) }
    }

    private fun configKey() = listOf(prefs.mode, prefs.haUrl, prefs.haToken, prefs.directUrl, prefs.appKey, prefs.name).joinToString("|")

    private fun nameParam() = if (prefs.name.isNotEmpty()) "name=" + Uri.encode(prefs.name) else ""

    private fun pageUrl(): String {
        val key = if (prefs.mode == "direct") "key=" + Uri.encode(prefs.appKey) else ""
        val q = listOf(key, nameParam()).filter { it.isNotEmpty() }.joinToString("&")
        return Connector.base(prefs) + (if (q.isNotEmpty()) "?$q" else "")
    }

    /** Show the page: [copy] from this phone, or straight from the add-on when null. */
    private fun showPage(copy: PageStore.Copy?) {
        onScreen = copy
        pageBase = Connector.base(prefs)
        if (copy != null) showingMessage = false
        web.loadUrl(pageUrl())
    }

    /** Load the Baby Feeds screens for the current settings: the last screen at once if this phone has it, and connect behind it. */
    private fun load() {
        loadedConfig = configKey()
        store.openFor(listOf(prefs.mode, prefs.haUrl, prefs.haToken, prefs.directUrl, prefs.appKey).joinToString("|"))
        session = null
        val copy = store.copy()
        link = "connecting"
        if (copy != null && store.state != null) showPage(copy)
        else { onScreen = null; showMessage(if (prefs.mode == "ha") "Connecting to Home Assistant…" else "Connecting…", null) }
        connect()
    }

    private fun connect() {
        main.removeCallbacks(retry)
        setLink("connecting")
        if (loading) return
        loading = true
        val config = loadedConfig
        thread {
            val connector = Connector(prefs, store)
            val result = try { connector.connect() } catch (e: Exception) { e }
            main.post {
                loading = false
                when {
                    isDestroyed -> {}
                    config != loadedConfig -> connect() // settings changed meanwhile
                    result is Connector.Result -> connected(connector, result)
                    else -> failed(result as Exception)
                }
            }
        }
    }

    private fun connected(connector: Connector, r: Connector.Result) {
        session = r.session
        sessionAt = System.currentTimeMillis()
        r.session?.let { setIngressCookie(it) }
        val needPage = showingMessage || pulling || pageBase != r.base || (r.legacy && onScreen != null)
        val wasPulling = pulling
        if (r.legacy) { // nothing to keep: the page can't start without a connection
            pulling = false
            link = "online"
            if (wasPulling) web.clearCache(true)
            if (needPage) showPage(null) else { setLink("online"); openTarget() }
            return
        }
        if (!wasPulling) {
            link = "online"
            if (needPage) showPage(if (r.list == null && store.state != null) store.copy() else null)
            else { setLink("online"); openTarget() }
        }
        if (r.list == null && !wasPulling) return
        val config = loadedConfig
        // New version (or the first one): fetch it behind the page, a little later so it doesn't slow the feeds down.
        thread {
            if (!wasPulling) Thread.sleep(3000)
            val copy = try {
                if (r.list == null) store.copy()
                else if (config != loadedConfig) null
                else store.sync(r.list, r.etag) { connector.download(it, r.session) }
            } catch (e: Exception) { null }
            main.post {
                if (isDestroyed || config != loadedConfig) return@post
                if (wasPulling) {
                    pulling = false
                    link = "online"
                    if (copy == null) web.clearCache(true)
                    showPage(copy)
                    thread { store.tidy(copy) }
                } else if (copy != null) switchTo(copy)
            }
        }
    }

    /** A newer version has arrived behind the page: change over if nobody is in the middle of something, otherwise next time. */
    private fun switchTo(copy: PageStore.Copy) {
        val old = onScreen
        if (old == null || showingMessage) { thread { store.tidy(old) }; return } // the page on screen is already the new one
        web.evaluateJavascript("(function(){return window.babyBusy?!!window.babyBusy():true})()") { busy ->
            if (busy == "false" && onScreen === old && target == null) showPage(copy)
            val shown = onScreen
            thread { store.tidy(shown) }
        }
    }

    private fun failed(e: Exception) {
        swipe.isRefreshing = false
        if (pulling && !showingMessage) android.widget.Toast.makeText(this, "Can't connect right now", android.widget.Toast.LENGTH_LONG).show()
        pulling = false
        if (e is HaSession.Refused) { store.wipe(); onScreen = null } // this phone may no longer see the data
        if (showingMessage || e is HaSession.Refused) {
            link = "failed"
            showMessage("Can't connect", e.message ?: "Check your internet connection and the settings.")
        } else {
            setLink("failed")
            if (resumed) main.postDelayed(retry, 10_000)
        }
    }

    /** Tell the page whether there is a connection. Pages from before add-on 1.14 don't listen. */
    private fun setLink(state: String) {
        link = state
        if (!showingMessage) web.evaluateJavascript("window.babyLink&&window.babyLink('$state')", null)
    }

    /** Pull-to-refresh: the newest page and pictures, with a working session. */
    private fun pullRefresh() {
        if (showingMessage) { load(); return }
        pulling = true
        connect()
    }

    private fun setIngressCookie(s: String) {
        val cm = CookieManager.getInstance()
        cm.setCookie(prefs.haUrl, "ingress_session=$s; Path=/api/hassio_ingress/; Secure; SameSite=Strict")
        cm.flush()
    }

    private fun showMessage(title: String, detail: String?) {
        val esc = { s: String -> s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") }
        val html = """
            <!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1">
            <style>
              body{margin:0;font:16px system-ui,sans-serif;background:#f6f1ea;color:#2b2520;display:flex;min-height:100vh;align-items:center;justify-content:center}
              @media (prefers-color-scheme: dark){body{background:#16130f;color:#f1e9df}.c{background:#211c17!important;border-color:#342c24!important}}
              .c{background:#fffdf9;border:1px solid #e9e1d6;border-radius:18px;padding:22px;margin:16px;max-width:420px}
              h1{font-size:20px;margin:0 0 8px} p{color:#8a7f74;margin:0 0 16px}
              button{font:inherit;font-weight:650;border:0;border-radius:14px;padding:13px;width:100%;margin-top:8px;background:#d9713c;color:#fff}
              button.g{background:#f3e4d7;color:#2b2520}
            </style></head><body><div class="c">
              <h1>${esc(title)}</h1>
              ${if (detail != null) "<p>${esc(detail)}</p><button onclick=\"BabyApp.reload()\">Try again</button><button class=\"g\" onclick=\"BabyApp.openSettings()\">Settings</button>" else ""}
            </div></body></html>
        """.trimIndent()
        showingMessage = true
        web.loadDataWithBaseURL(null, html, "text/html", "utf-8", null)
    }

    private inner class Client : WebViewClient() {
        /** The page and its pictures come from this phone; everything else (the feeds) from the add-on. Runs in the background. */
        override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
            val copy = onScreen ?: return null
            if (request.method != "GET") return null
            val url = request.url.toString().substringBefore('#').substringBefore('?')
            val base = Connector.base(prefs)
            if (!url.startsWith(base)) return null
            val name = url.removePrefix(base).ifEmpty { PageStore.PAGE }
            val body = store.bytes(copy, name) ?: return null
            val type = when (name.substringAfterLast('.')) {
                "html" -> "text/html"
                "png" -> "image/png"
                "svg" -> "image/svg+xml"
                "json" -> "application/json"
                "webmanifest" -> "application/manifest+json"
                else -> return null
            }
            return WebResourceResponse(type, if (type.startsWith("image/png")) null else "utf-8", 200, "OK",
                mapOf("Cache-Control" to "no-store"), body.inputStream())
        }

        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
            val url = request.url.toString()
            val own = url.startsWith(prefs.haUrl.ifEmpty { "\u0000" }) || url.startsWith(prefs.directUrl.ifEmpty { "\u0000" })
            if (!own) { // open other links outside the app
                startActivity(Intent(Intent.ACTION_VIEW, request.url))
                return true
            }
            return false
        }

        override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
            if (request.isForMainFrame) {
                showMessage("Can't reach the server", "${error.description}. Check your internet connection" +
                    (if (prefs.mode == "direct") " and that Tailscale is on." else "."))
            }
        }

        override fun onPageFinished(view: WebView, url: String) {
            view.visibility = View.VISIBLE
            swipe.isRefreshing = false
            if (url.startsWith("http")) { // the real Baby Feeds page, not the status card
                showingMessage = false
                view.clearHistory()
                setLink(link) // in case it changed while the page was loading
                openTarget()
            }
        }
    }

    /** Called from the web page (Settings tab and error screens). */
    private inner class Bridge {
        @JavascriptInterface fun openSettings() { main.post { startActivity(Intent(this@MainActivity, SettingsActivity::class.java)) } }
        @JavascriptInterface fun reload() { main.post { load() } }
        /** Starting from the last screen: what it showed, and whether there is a connection yet. */
        @JavascriptInterface fun saved(): String = store.state ?: ""
        @JavascriptInterface fun link(): String = link
        @JavascriptInterface fun save(json: String) { if (link == "online" && configKey() == loadedConfig) store.state = json }
        @JavascriptInterface fun retry() { main.post { connect() } }
        /** Home Assistant no longer accepts the session. */
        @JavascriptInterface fun expired() { main.post { if (!loading) { store.dropSession(); connect() } } }
        @JavascriptInterface fun isApp(): Boolean = true
        @JavascriptInterface fun checkForUpdate() { main.post { updater.check(manual = true) } }
        @JavascriptInterface fun version(): String = "1.0." + BuildConfig.VERSION_CODE
        /** New data for the home screen widget, sent each time the page loads or something is logged. */
        @JavascriptInterface fun widget(json: String) { BabyWidget.update(applicationContext, json) }
        @JavascriptInterface fun addWidget() {
            main.post {
                val manager = android.appwidget.AppWidgetManager.getInstance(this@MainActivity)
                val asked = manager.isRequestPinAppWidgetSupported &&
                    manager.requestPinAppWidget(android.content.ComponentName(this@MainActivity, BabyWidget::class.java), null, null)
                if (!asked) android.widget.Toast.makeText(this@MainActivity,
                    "Hold an empty spot on your home screen, tap Widgets and choose Baby Feeds.", android.widget.Toast.LENGTH_LONG).show()
            }
        }
        /** Share a picture made by the page (base64 PNG), e.g. the month-birthday card. */
        @JavascriptInterface fun shareImage(base64: String, fileName: String) {
            thread {
                try {
                    val dir = java.io.File(cacheDir, "share").apply { mkdirs() }
                    val safe = fileName.replace(Regex("[^A-Za-z0-9._-]"), "_").ifBlank { "baby-feeds.png" }
                    val f = java.io.File(dir, safe)
                    f.writeBytes(android.util.Base64.decode(base64, android.util.Base64.DEFAULT))
                    val uri = androidx.core.content.FileProvider.getUriForFile(this@MainActivity, "$packageName.updates", f)
                    val send = Intent(Intent.ACTION_SEND).setType("image/png").putExtra(Intent.EXTRA_STREAM, uri)
                        .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    main.post { startActivity(Intent.createChooser(send, "Share card")) }
                } catch (e: Exception) {
                    main.post { android.widget.Toast.makeText(this@MainActivity, "Couldn't share: ${e.message}", android.widget.Toast.LENGTH_LONG).show() }
                }
            }
        }
    }

    companion object {
        private const val OPEN = "open"
        private val TARGET = Regex("[a-z]+(:[a-z]+(:\\d{4}-\\d{2}-\\d{2})?)?")

        /** Opens the app on a screen: "today", "feed", "solid", "reports:day" or "reports:week" (these two may end in a date). */
        fun openIntent(ctx: android.content.Context, target: String): Intent = Intent(ctx, MainActivity::class.java)
            .setAction("open.$target") // makes each target its own PendingIntent
            .putExtra(OPEN, target)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
    }
}
