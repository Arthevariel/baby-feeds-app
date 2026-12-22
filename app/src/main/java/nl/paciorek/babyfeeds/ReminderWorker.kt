package nl.paciorek.babyfeeds

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.Worker
import androidx.work.WorkerParameters
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONObject
import java.util.concurrent.TimeUnit

/**
 * Every ~15 minutes: ask the add-on what is due (/api/reminders) and show a notification.
 * The add-on decides (interval, quiet hours, shared by both phones); the phone only shows it once
 * per feed and removes it again when a new feed has been logged.
 */
class ReminderWorker(ctx: Context, params: WorkerParameters) : Worker(ctx, params) {

    override fun doWork(): Result {
        val prefs = Prefs(applicationContext)
        if (!prefs.isConfigured || !prefs.remindersOn) { cancelAll(applicationContext); return Result.success() }
        val json = try { fetch(prefs) } catch (e: Exception) { return Result.success() } // try again next round
        val nm = NotificationManagerCompat.from(applicationContext)

        val feed = json.optJSONObject("feed")
        if (feed != null && feed.optBoolean("due")) {
            val key = feed.optString("key")
            if (key != prefs.lastFeedReminder) {
                show(FEED_ID, feed.optString("title"), feed.optString("text"))
                prefs.lastFeedReminder = key
            }
        } else nm.cancel(FEED_ID)

        val meds = json.optJSONArray("meds")
        val seen = prefs.medReminders.toMutableSet()
        val dueKeys = mutableSetOf<String>()
        if (meds != null) for (i in 0 until meds.length()) {
            val m = meds.getJSONObject(i)
            val key = m.optString("key")
            dueKeys += key
            if (key !in seen) { show(MED_ID + (key.substringBefore('|').hashCode() and 0xfff), m.optString("title"), m.optString("text")); seen += key }
        }
        // A vitamin that was logged in the meantime: take its notification away.
        for (k in seen.filter { it !in dueKeys }) nm.cancel(MED_ID + (k.substringBefore('|').hashCode() and 0xfff))
        prefs.medReminders = seen.filter { it in dueKeys }.toSet()
        return Result.success()
    }

    private fun fetch(prefs: Prefs): JSONObject {
        val http = OkHttpClient.Builder().callTimeout(30, TimeUnit.SECONDS).build()
        val req = if (prefs.mode == "ha") {
            val ha = HaSession(prefs.haUrl, prefs.haToken)
            var s = prefs.bgSession
            if (s.isEmpty() || !ha.validate(s)) { s = ha.createSession(); prefs.bgSession = s }
            val path = prefs.ingressPath.let { if (it.endsWith("/")) it else "$it/" }
            Request.Builder().url(prefs.haUrl + path + "api/reminders").header("Cookie", "ingress_session=$s").build()
        } else {
            Request.Builder().url(prefs.directUrl + "/api/reminders").header("X-App-Key", prefs.appKey).build()
        }
        http.newCall(req).execute().use { r ->
            if (!r.isSuccessful) throw IllegalStateException("HTTP ${r.code}")
            return JSONObject(r.body!!.string())
        }
    }

    private fun show(id: Int, title: String, text: String) {
        val ctx = applicationContext
        if (Build.VERSION.SDK_INT >= 33 &&
            ctx.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
        ensureChannel(ctx)
        val open = PendingIntent.getActivity(ctx, 0, Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val n = NotificationCompat.Builder(ctx, CHANNEL)
            .setSmallIcon(R.drawable.ic_stat_bottle)
            .setColor(0xFFD9713C.toInt())
            .setContentTitle(title)
            .setContentText(text)
            .setContentIntent(open)
            .setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_DEFAULT)
            .build()
        try { NotificationManagerCompat.from(ctx).notify(id, n) } catch (_: SecurityException) { }
    }

    companion object {
        private const val CHANNEL = "reminders"
        private const val FEED_ID = 1001
        private const val MED_ID = 2000
        private const val WORK = "baby-reminders"

        fun ensureChannel(ctx: Context) {
            val nm = ctx.getSystemService(NotificationManager::class.java)
            if (nm.getNotificationChannel(CHANNEL) == null) {
                nm.createNotificationChannel(NotificationChannel(CHANNEL, "Feed & vitamin reminders", NotificationManager.IMPORTANCE_DEFAULT).apply {
                    description = "When a feed is due, or a daily vitamin hasn't been given yet"
                })
            }
        }

        /** Start (or keep) the 15-minute check; stop it when reminders are off on this phone. */
        fun schedule(ctx: Context) {
            val wm = WorkManager.getInstance(ctx)
            if (!Prefs(ctx).remindersOn) { wm.cancelUniqueWork(WORK); cancelAll(ctx); return }
            val req = PeriodicWorkRequestBuilder<ReminderWorker>(15, TimeUnit.MINUTES)
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .build()
            wm.enqueueUniquePeriodicWork(WORK, ExistingPeriodicWorkPolicy.KEEP, req)
        }

        fun cancelAll(ctx: Context) {
            val nm = NotificationManagerCompat.from(ctx)
            nm.cancel(FEED_ID)
            // vitamin notifications use ids from MED_ID up
            for (k in Prefs(ctx).medReminders) nm.cancel(MED_ID + (k.substringBefore('|').hashCode() and 0xfff))
        }
    }
}
