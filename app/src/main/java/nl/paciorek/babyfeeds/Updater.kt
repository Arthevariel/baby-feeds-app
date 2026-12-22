package nl.paciorek.babyfeeds

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.widget.Toast
import androidx.core.content.FileProvider
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONObject
import java.io.File
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

/**
 * Checks GitHub Releases for a newer build and installs it in place.
 * Releases are tagged build-<n>, where n is the APK's versionCode.
 */
class Updater(private val activity: Activity) {

    private data class Release(val build: Int, val name: String, val notes: String, val apkUrl: String)

    private val main = Handler(Looper.getMainLooper())
    private val prefs = activity.getSharedPreferences("babyfeeds", Context.MODE_PRIVATE)
    private var pendingInstall: File? = null

    private val installedBuild: Int
        get() = BuildConfig.VERSION_CODE

    /** Automatic check: at most every 6 hours, silent unless there's an update. */
    fun checkIfDue() {
        val last = prefs.getLong("updateCheckedAt", 0)
        if (System.currentTimeMillis() - last < 6 * 3600_000L) return
        check(manual = false)
    }

    /** Manual check from the settings screens: always says something. */
    fun check(manual: Boolean) {
        thread {
            val release = try { latest() } catch (e: Exception) { null }
            prefs.edit().putLong("updateCheckedAt", System.currentTimeMillis()).apply()
            main.post {
                if (activity.isFinishing) return@post
                when {
                    release == null -> if (manual) toast("Couldn't check for updates. Try again later.")
                    release.build > installedBuild -> offer(release)
                    manual -> toast("You have the latest version (1.0.$installedBuild).")
                }
            }
        }
    }

    private fun latest(): Release {
        val req = Request.Builder()
            .url("https://api.github.com/repos/$REPO/releases/latest")
            .header("Accept", "application/vnd.github+json")
            .build()
        client.newCall(req).execute().use { res ->
            if (!res.isSuccessful) throw IllegalStateException("GitHub answered ${res.code}")
            val json = JSONObject(res.body!!.string())
            val build = json.optString("tag_name").removePrefix("build-").toIntOrNull() ?: 0
            val assets = json.optJSONArray("assets")
            var url = ""
            for (i in 0 until (assets?.length() ?: 0)) {
                val a = assets!!.getJSONObject(i)
                if (a.optString("name").endsWith(".apk")) { url = a.optString("browser_download_url"); break }
            }
            if (url.isEmpty()) throw IllegalStateException("No APK in the latest release")
            return Release(build, json.optString("name"), json.optString("body"), url)
        }
    }

    private fun offer(r: Release) {
        val notes = r.notes.lines().firstOrNull { it.isNotBlank() }?.take(200)
        AlertDialog.Builder(activity)
            .setTitle("Update available")
            .setMessage("${r.name} is ready (you have 1.0.$installedBuild)." + (if (notes != null) "\n\n$notes" else ""))
            .setPositiveButton("Update now") { _, _ -> download(r) }
            .setNegativeButton("Later", null)
            .show()
    }

    private fun download(r: Release) {
        toast("Downloading the update…")
        thread {
            try {
                val dir = File(activity.cacheDir, "updates").apply { mkdirs() }
                dir.listFiles()?.forEach { it.delete() }
                val file = File(dir, "BabyFeeds-${r.build}.apk")
                client.newCall(Request.Builder().url(r.apkUrl).build()).execute().use { res ->
                    if (!res.isSuccessful) throw IllegalStateException("Download failed (${res.code})")
                    file.outputStream().use { out -> res.body!!.byteStream().copyTo(out) }
                }
                main.post { install(file) }
            } catch (e: Exception) {
                main.post { toast("Update failed: ${e.message}") }
            }
        }
    }

    private fun install(file: File) {
        if (!activity.packageManager.canRequestPackageInstalls()) {
            // Android asks once per phone whether this app may install updates.
            pendingInstall = file
            AlertDialog.Builder(activity)
                .setTitle("One-time permission")
                .setMessage("Android needs your OK once to let Baby Feeds install its own updates. On the next screen, turn on \"Allow from this source\", then come back.")
                .setPositiveButton("Continue") { _, _ ->
                    activity.startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:${activity.packageName}")))
                }
                .setNegativeButton("Cancel", null)
                .show()
            return
        }
        val uri = FileProvider.getUriForFile(activity, "${activity.packageName}.updates", file)
        activity.startActivity(Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, "application/vnd.android.package-archive")
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
        })
    }

    /** Call from onResume: finishes an install that was waiting for the permission. */
    fun resumePendingInstall() {
        val f = pendingInstall ?: return
        if (activity.packageManager.canRequestPackageInstalls() && f.exists()) {
            pendingInstall = null
            install(f)
        }
    }

    private fun toast(msg: String) = Toast.makeText(activity, msg, Toast.LENGTH_LONG).show()

    companion object {
        const val REPO = "Arthevariel/baby-feeds-app"
        private val client = OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(60, TimeUnit.SECONDS)
            .build()
    }
}
