package nl.paciorek.babyfeeds

import android.app.AlarmManager
import android.app.Application
import android.app.Notification
import android.app.NotificationManager
import android.appwidget.AppWidgetManager
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.view.View
import android.widget.FrameLayout
import android.widget.TextView
import androidx.test.core.app.ApplicationProvider
import androidx.work.WorkInfo
import androidx.work.WorkManager
import androidx.work.testing.WorkManagerTestInitHelper
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File

/** Everything here is made-up data against a pretend add-on. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class RemindersTest {

    private val app: Application = ApplicationProvider.getApplicationContext()
    private val server = MockWebServer()
    private val prefs = Prefs(app)
    private val nm = app.getSystemService(NotificationManager::class.java)
    private val alarms = shadowOf(app.getSystemService(AlarmManager::class.java))
    private val later = System.currentTimeMillis() + 5 * 3600_000L
    private val widget = """{"lastAt":${System.currentTimeMillis()},"lastTime":"14:30","ml":120,"sender":"Papa","nextTime":"17:45"}"""

    @Before fun setUp() {
        WorkManagerTestInitHelper.initializeTestWorkManager(app)
        shadowOf(app).grantPermissions(android.Manifest.permission.POST_NOTIFICATIONS)
        server.start()
        prefs.mode = "direct"; prefs.directUrl = server.url("/").toString(); prefs.appKey = "test"
    }

    @After fun tearDown() = server.shutdown()

    private fun answer(notes: String = "", next: Long? = later) = server.enqueue(MockResponse().setBody(
        """{"feed":{"due":false},"meds":[],"notes":[$notes],"nextSummaryAt":$next,"widget":$widget}"""))
    private fun note(key: String, open: String) = """{"key":"$key","title":"T $key","text":"x","open":"$open"}"""
    private fun shown(id: Int): Notification? = nm.activeNotifications.firstOrNull { it.id == id }?.notification
    private fun addWidget(): Int = shadowOf(AppWidgetManager.getInstance(app)).createWidget(BabyWidget::class.java, R.layout.widget)
    private fun periodic() = WorkManager.getInstance(app).getWorkInfosForUniqueWork("baby-reminders").get().any { it.state == WorkInfo.State.ENQUEUED }

    @Test fun summaryShowsOnceOnItsOwnChannelAndSetsTheNextAlarm() {
        answer(note("summary|2026-12-19", "reports:day:2026-12-19"))
        assertTrue(ReminderWorker.check(app))
        val n = shown(ReminderWorker.SUMMARY_ID)!!
        assertEquals(ReminderWorker.SUMMARY_CHANNEL, n.channelId)
        assertEquals("reports:day:2026-12-19", shadowOf(n.contentIntent).savedIntent.getStringExtra("open"))
        val alarm = alarms.scheduledAlarms.single()
        assertEquals(later + 60_000, alarm.triggerAtMs)
        assertTrue(alarm.allowWhileIdle)
        nm.cancelAll()
        answer(note("summary|2026-12-19", "reports:day:2026-12-19"))
        ReminderWorker.check(app)
        assertNull(shown(ReminderWorker.SUMMARY_ID))
        answer(note("summary|2026-12-20", "reports:week:2026-12-20"))
        ReminderWorker.check(app)
        assertNotNull(shown(ReminderWorker.SUMMARY_ID))
    }

    @Test fun whatsappWarningShowsOncePerOutageAndGoesAwayAgain() {
        answer(note("whatsapp|1", "today")); ReminderWorker.check(app)
        assertEquals(ReminderWorker.CHANNEL, shown(ReminderWorker.WHATSAPP_ID)!!.channelId)
        answer(); ReminderWorker.check(app)
        assertNull(shown(ReminderWorker.WHATSAPP_ID))
        answer(note("whatsapp|1", "today")); ReminderWorker.check(app)
        assertNull(shown(ReminderWorker.WHATSAPP_ID))
    }

    @Test fun olderAddOnStillWorks() {
        server.enqueue(MockResponse().setBody("""{"feed":{"due":true,"key":"a","title":"Last feed","text":"x"},"meds":[]}"""))
        assertTrue(ReminderWorker.check(app))
        assertNotNull(shown(1001))
        assertTrue(alarms.scheduledAlarms.isEmpty())
    }

    @Test fun alarmIsKeptWhenTheAddOnCannotBeReachedAndSetAgainAfterRestart() {
        server.enqueue(MockResponse().setResponseCode(500))
        assertFalse(ReminderWorker.check(app))
        prefs.nextSummaryAt = System.currentTimeMillis() - 3600_000 // missed it
        SummaryAlarm().onReceive(app, Intent(Intent.ACTION_BOOT_COMPLETED))
        val at = alarms.scheduledAlarms.single().triggerAtMs
        assertTrue(at > System.currentTimeMillis() + 22 * 3600_000L && at < System.currentTimeMillis() + 24 * 3600_000L)
        prefs.remindersOn = false
        ReminderWorker.schedule(app)
        assertTrue(alarms.scheduledAlarms.isEmpty())
    }

    @Test fun backgroundCheckRunsForRemindersOrAWidget() {
        ReminderWorker.schedule(app); assertTrue(periodic())
        prefs.remindersOn = false
        ReminderWorker.schedule(app); assertFalse(periodic())
        addWidget()
        ReminderWorker.schedule(app); assertTrue(periodic())
        answer(note("summary|2026-12-19", "reports:day")) // reminders off: fills the widget, shows nothing
        ReminderWorker.check(app)
        assertTrue(nm.activeNotifications.isEmpty())
        assertEquals("14:30", JSONObject(prefs.widgetData).getString("lastTime"))
    }

    @Test fun widgetFillsAtOnceAndItsButtonsOpenTheRightScreen() {
        val id = addWidget()
        BabyWidget.update(app, widget)
        val v = shadowOf(AppWidgetManager.getInstance(app)).getViewFor(id)
        assertEquals("14:30 · 120 ml · Papa", v.findViewById<TextView>(R.id.widget_last).text)
        assertEquals("Next around 17:45", v.findViewById<TextView>(R.id.widget_next).text)
        for ((view, target) in listOf(R.id.widget_feed to "feed", R.id.widget_solid to "solid", R.id.widget_root to "today")) {
            v.findViewById<View>(view).performClick()
            assertEquals(target, shadowOf(app).nextStartedActivity.getStringExtra("open"))
        }
        BabyWidget.update(app, "not json") // ignored
        assertEquals("14:30", JSONObject(prefs.widgetData).getString("lastTime"))
    }

    @Test fun widgetText() {
        val noon = java.util.Calendar.getInstance().apply { set(2026, 11, 21, 12, 0, 0) }.timeInMillis
        fun text(at: Long, rest: String) = BabyWidget.lastText(JSONObject("""{"lastAt":$at,"lastTime":"12:00",$rest}"""), noon)
        assertEquals("12:00 · 90 ml · Mama", text(noon, "\"ml\":90,\"sender\":\"Mama\""))
        assertEquals("Sun 12:00 · Mama", text(noon - 24 * 3600_000L, "\"ml\":null,\"sender\":\"Mama\""))
        assertNull(BabyWidget.lastText(JSONObject("""{"lastAt":null,"lastTime":null}""")))
    }

    @Test fun mainScreenTakesOnlyPlainTargets() {
        fun target(open: String): Any? {
            val a = org.robolectric.Robolectric.buildActivity(MainActivity::class.java, MainActivity.openIntent(app, open)).create().get()
            return MainActivity::class.java.getDeclaredField("target").apply { isAccessible = true }.get(a)
        }
        assertEquals("reports:week:2026-12-20", target("reports:week:2026-12-20"))
        assertEquals("feed", target("feed"))
        assertNull(target("feed');alert('x"))
    }

    @Test @Config(sdk = [35], qualifiers = "+xhdpi") fun drawLight() = draw("light")
    @Test @Config(sdk = [35], qualifiers = "+night-xhdpi") fun drawDark() = draw("dark")

    /** Pictures of the widget to look at: app/build/widget/ */
    private fun draw(name: String) {
        prefs.widgetData = widget
        val d = app.resources.displayMetrics.density
        for ((w, h) in listOf(340 to 70, 270 to 56)) {
            val box = FrameLayout(app)
            box.addView(BabyWidget.views(app).apply(app, box))
            val pw = (w * d).toInt(); val ph = (h * d).toInt()
            box.measure(View.MeasureSpec.makeMeasureSpec(pw, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(ph, View.MeasureSpec.EXACTLY))
            box.layout(0, 0, pw, ph)
            val bmp = Bitmap.createBitmap(pw, ph, Bitmap.Config.ARGB_8888)
            box.draw(Canvas(bmp))
            val f = File("build/widget/$name-$w.png").apply { parentFile!!.mkdirs() }
            f.outputStream().use { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }
            assertTrue(box.findViewById<TextView>(R.id.widget_last).width > 0)
        }
    }
}
