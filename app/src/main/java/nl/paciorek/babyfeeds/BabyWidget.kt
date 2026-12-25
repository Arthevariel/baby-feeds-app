package nl.paciorek.babyfeeds

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.view.View
import android.widget.RemoteViews
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * Home screen widget: last feed, the next one expected, and buttons to log a feed or solids.
 * It shows clock times only, so it stays right between updates. The add-on sends what it shows
 * ("widget" in /api/state and /api/reminders); the last version is kept on the phone.
 */
class BabyWidget : AppWidgetProvider() {

    override fun onUpdate(ctx: Context, manager: AppWidgetManager, ids: IntArray) = draw(ctx)

    /** First widget placed: keep it fresh in the background, and fill it right away. */
    override fun onEnabled(ctx: Context) {
        ReminderWorker.schedule(ctx)
        ReminderWorker.checkSoon(ctx)
    }

    override fun onDisabled(ctx: Context) = ReminderWorker.schedule(ctx)

    companion object {
        private fun ids(ctx: Context): IntArray =
            AppWidgetManager.getInstance(ctx)?.getAppWidgetIds(ComponentName(ctx, BabyWidget::class.java)) ?: IntArray(0)

        fun exists(ctx: Context): Boolean = ids(ctx).isNotEmpty()

        /** New data from the add-on. */
        fun update(ctx: Context, json: String) {
            try { JSONObject(json) } catch (_: Exception) { return }
            Prefs(ctx).widgetData = json
            draw(ctx)
        }

        private fun draw(ctx: Context) {
            val ids = ids(ctx)
            if (ids.isNotEmpty()) AppWidgetManager.getInstance(ctx).updateAppWidget(ids, views(ctx))
        }

        fun views(ctx: Context): RemoteViews {
            val d = try { JSONObject(Prefs(ctx).widgetData) } catch (_: Exception) { JSONObject() }
            val v = RemoteViews(ctx.packageName, R.layout.widget)
            val last = lastText(d)
            v.setTextViewText(R.id.widget_last, last ?: ctx.getString(R.string.widget_empty))
            val next = if (d.isNull("nextTime")) "" else "Next around " + d.optString("nextTime")
            v.setTextViewText(R.id.widget_next, next)
            v.setViewVisibility(R.id.widget_next, if (next.isEmpty()) View.GONE else View.VISIBLE)
            v.setOnClickPendingIntent(R.id.widget_root, open(ctx, "today"))
            v.setOnClickPendingIntent(R.id.widget_feed, open(ctx, "feed"))
            v.setOnClickPendingIntent(R.id.widget_solid, open(ctx, "solid"))
            return v
        }

        /** "14:30 · 120 ml · Adam"; with the weekday in front when it wasn't today. */
        fun lastText(d: JSONObject, now: Long = System.currentTimeMillis()): String? {
            if (d.isNull("lastTime")) return null
            val at = Date(d.optLong("lastAt"))
            val day = SimpleDateFormat("yyyyMMdd", Locale.ROOT)
            val time = (if (day.format(at) == day.format(Date(now))) "" else SimpleDateFormat("EEE ", Locale.ENGLISH).format(at)) + d.optString("lastTime")
            return listOfNotNull(time, if (d.isNull("ml")) null else "${d.optInt("ml")} ml", d.optString("sender").ifBlank { null }).joinToString(" · ")
        }

        private fun open(ctx: Context, target: String): PendingIntent = PendingIntent.getActivity(ctx, 0, MainActivity.openIntent(ctx, target),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
    }
}
