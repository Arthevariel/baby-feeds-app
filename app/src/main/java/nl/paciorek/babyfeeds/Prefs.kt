package nl.paciorek.babyfeeds

import android.content.Context

/** Connection settings, stored on the phone only. */
class Prefs(context: Context) {
    private val p = context.getSharedPreferences("babyfeeds", Context.MODE_PRIVATE)

    /** "ha" = through Home Assistant (Nabu Casa), "direct" = straight to the add-on (Tailscale / home Wi-Fi). */
    var mode: String
        get() = p.getString("mode", "ha") ?: "ha"
        set(v) = p.edit().putString("mode", v).apply()

    /** Home Assistant address, e.g. https://abc123.ui.nabu.casa */
    var haUrl: String
        get() = p.getString("haUrl", "") ?: ""
        set(v) = p.edit().putString("haUrl", v.trim().trimEnd('/')).apply()

    /** Home Assistant long-lived access token. */
    var haToken: String
        get() = p.getString("haToken", "") ?: ""
        set(v) = p.edit().putString("haToken", v.trim()).apply()

    /** Ingress path of the add-on; looked up automatically when possible. */
    var ingressPath: String
        get() = p.getString("ingressPath", DEFAULT_INGRESS) ?: DEFAULT_INGRESS
        set(v) = p.edit().putString("ingressPath", v).apply()

    /** Direct mode: add-on address, e.g. http://100.101.102.103:8088 */
    var directUrl: String
        get() = p.getString("directUrl", "") ?: ""
        set(v) = p.edit().putString("directUrl", v.trim().trimEnd('/')).apply()

    /** Direct mode: app_key from the add-on options. */
    var appKey: String
        get() = p.getString("appKey", "") ?: ""
        set(v) = p.edit().putString("appKey", v.trim()).apply()

    /** Name shown on entries logged from this phone. */
    var name: String
        get() = p.getString("name", "") ?: ""
        set(v) = p.edit().putString("name", v.trim()).apply()

    /** Feed & vitamin reminders on this phone (the timing is set in the app's Settings tab, shared). */
    var remindersOn: Boolean
        get() = p.getBoolean("remindersOn", true)
        set(v) = p.edit().putBoolean("remindersOn", v).apply()

    /** Vibrate for reminders even when the phone is on mute. */
    var buzzWhenMuted: Boolean
        get() = p.getBoolean("buzzWhenMuted", false)
        set(v) = p.edit().putBoolean("buzzWhenMuted", v).apply()

    /** Background bookkeeping for reminders. */
    var lastFeedReminder: String
        get() = p.getString("lastFeedReminder", "") ?: ""
        set(v) = p.edit().putString("lastFeedReminder", v).apply()
    var medReminders: Set<String>
        get() = p.getStringSet("medReminders", emptySet()) ?: emptySet()
        set(v) = p.edit().putStringSet("medReminders", v).apply()
    /** Keys of notes (summaries, WhatsApp offline) already shown on this phone, newest last. */
    var shownNotes: List<String>
        get() = (p.getString("shownNotes", "") ?: "").split('\n').filter { it.isNotEmpty() }
        set(v) = p.edit().putString("shownNotes", v.takeLast(30).joinToString("\n")).apply()
    /** When the next summary is ready (0 = never), as told by the add-on. */
    var nextSummaryAt: Long
        get() = p.getLong("nextSummaryAt", 0)
        set(v) = p.edit().putLong("nextSummaryAt", v).apply()
    /** What the home screen widget shows (JSON from the add-on). */
    var widgetData: String
        get() = p.getString("widgetData", "{}") ?: "{}"
        set(v) = p.edit().putString("widgetData", v).apply()
    var bgSession: String
        get() = p.getString("bgSession", "") ?: ""
        set(v) = p.edit().putString("bgSession", v).apply()
    var askedNotifications: Boolean
        get() = p.getBoolean("askedNotifications", false)
        set(v) = p.edit().putBoolean("askedNotifications", v).apply()

    val isConfigured: Boolean
        get() = if (mode == "ha") haUrl.isNotEmpty() && haToken.isNotEmpty() else directUrl.isNotEmpty() && appKey.isNotEmpty()

    companion object {
        const val ADDON_SLUG = "local_baby_feed_bot"
        const val DEFAULT_INGRESS = "/api/hassio_ingress/MrAQ9Agd6rzq9j4B-vHM4AJ038gCGy9oj_t35rlRGnQ/"
    }
}
