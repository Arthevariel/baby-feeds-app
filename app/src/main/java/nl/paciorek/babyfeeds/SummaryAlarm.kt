package nl.paciorek.babyfeeds

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import kotlin.concurrent.thread

/**
 * Wakes the phone for the "summary is ready" notification. The 15-minute check can be hours late while the
 * phone lies idle at night; this alarm still goes off. The add-on says when the next summary is due.
 */
class SummaryAlarm : BroadcastReceiver() {

    override fun onReceive(ctx: Context, intent: Intent) {
        val app = ctx.applicationContext
        if (intent.action != ACTION) { // phone restarted or app updated: alarms are gone, set it again
            if (Prefs(app).isConfigured) { arm(app); ReminderWorker.schedule(app) }
            return
        }
        val pending = goAsync()
        thread {
            try {
                // Android gives the network back for only a short while here. Too slow or offline: as soon as there's a connection.
                var ok = false
                thread { ok = ReminderWorker.check(app) }.join(20_000)
                if (!ok) { arm(app); ReminderWorker.checkSoon(app) }
            } finally { pending.finish() }
        }
    }

    companion object {
        const val ACTION = "nl.paciorek.babyfeeds.SUMMARY"
        private const val DAY = 24 * 3600_000L

        private fun intent(ctx: Context) = PendingIntent.getBroadcast(ctx, 0, Intent(ctx, SummaryAlarm::class.java).setAction(ACTION),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)

        /** Set the alarm for the next summary, or remove it when there is none to wait for. */
        fun arm(ctx: Context) {
            val prefs = Prefs(ctx)
            val am = ctx.getSystemService(AlarmManager::class.java)
            var at = prefs.nextSummaryAt
            if (at <= 0 || !prefs.remindersOn) { am.cancel(intent(ctx)); return }
            // A minute later, so the add-on's clock has passed the moment too.
            while (at + 60_000 <= System.currentTimeMillis()) at += DAY
            am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at + 60_000, intent(ctx))
        }
    }
}
