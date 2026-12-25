package nl.paciorek.babyfeeds

import android.app.Activity
import android.graphics.Color
import android.graphics.Typeface
import android.os.Bundle
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.RadioButton
import android.widget.RadioGroup
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast

/** Connection settings. Built in code to keep the app free of extra libraries. */
class SettingsActivity : Activity() {

    private lateinit var prefs: Prefs
    private var updaterRef: Updater? = null

    override fun onResume() {
        super.onResume()
        updaterRef?.resumePendingInstall()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prefs = Prefs(this)
        val dp = resources.displayMetrics.density
        fun px(v: Int) = (v * dp).toInt()

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(px(20), px(28), px(20), px(28))
        }
        fun title(t: String) = TextView(this).apply { text = t; textSize = 24f; setTypeface(typeface, Typeface.BOLD); setPadding(0, 0, 0, px(6)) }
        fun note(t: String) = TextView(this).apply { text = t; textSize = 14f; alpha = 0.7f; setPadding(0, px(2), 0, px(14)) }
        fun label(t: String) = TextView(this).apply { text = t; textSize = 13f; alpha = 0.7f; setPadding(0, px(12), 0, px(4)) }
        fun field(value: String, hint: String, secret: Boolean = false) = EditText(this).apply {
            setText(value); this.hint = hint; setSingleLine(true)
            inputType = if (secret) InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            else InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI
        }

        root.addView(title("Baby Feeds"))
        root.addView(note("How should this phone connect to your Home Assistant?"))

        val group = RadioGroup(this)
        val rbHa = RadioButton(this).apply { id = View.generateViewId(); text = "Through Home Assistant (Nabu Casa) — recommended" }
        val rbDirect = RadioButton(this).apply { id = View.generateViewId(); text = "Directly (Tailscale or home Wi-Fi)" }
        group.addView(rbHa); group.addView(rbDirect)
        root.addView(group)

        // Home Assistant mode
        val haBox = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        haBox.addView(label("Home Assistant address"))
        val haUrl = field(prefs.haUrl, "https://xxxxxxxx.ui.nabu.casa")
        haBox.addView(haUrl)
        haBox.addView(label("Long-lived access token"))
        val haToken = field(prefs.haToken, "Paste the token", secret = true)
        haBox.addView(haToken)
        haBox.addView(note("Create the token in Home Assistant: your profile → Security → Long-lived access tokens → Create token."))
        root.addView(haBox)

        // Direct mode
        val dBox = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        dBox.addView(label("Add-on address"))
        val dUrl = field(prefs.directUrl, "http://100.x.x.x:8088")
        dBox.addView(dUrl)
        dBox.addView(label("App key (app_key in the add-on options)"))
        val dKey = field(prefs.appKey, "App key", secret = true)
        dBox.addView(dKey)
        root.addView(dBox)

        root.addView(label("Your name (shown on entries you log)"))
        val name = field(prefs.name, "e.g. Adam").apply { inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_WORDS }
        root.addView(name)

        val remind = CheckBox(this).apply { text = "Reminders and summaries on this phone"; isChecked = prefs.remindersOn; textSize = 16f }
        root.addView(remind, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = px(18) })
        root.addView(note("When they come (hours, quiet night time, summaries) is set in Baby Feeds → Settings tab, the same for both phones."))

        val buzz = CheckBox(this).apply {
            text = "Vibrate even when this phone is on mute"; isChecked = prefs.buzzWhenMuted; textSize = 16f
            setOnCheckedChangeListener { _, on -> prefs.buzzWhenMuted = on }
        }
        root.addView(buzz)
        val test = Button(this).apply {
            text = "Send a test reminder"; isAllCaps = false
            setOnClickListener {
                if (ReminderWorker.allowed(this@SettingsActivity)) ReminderWorker.test(this@SettingsActivity)
                else {
                    // Switched off or silenced in Android: open the app's notification settings.
                    android.widget.Toast.makeText(this@SettingsActivity, "Notifications are off or silent for Baby Feeds. Allow them here.", android.widget.Toast.LENGTH_LONG).show()
                    startActivity(android.content.Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                        .putExtra(android.provider.Settings.EXTRA_APP_PACKAGE, packageName))
                }
            }
        }
        root.addView(test, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, px(48)).apply { topMargin = px(8) })

        val save = Button(this).apply {
            text = "Save and connect"
            setTextColor(Color.WHITE)
            setBackgroundColor(Color.parseColor("#d9713c"))
            gravity = Gravity.CENTER
        }
        root.addView(save, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, px(52)).apply { topMargin = px(22) })

        fun showMode() {
            val ha = rbHa.isChecked
            haBox.visibility = if (ha) View.VISIBLE else View.GONE
            dBox.visibility = if (ha) View.GONE else View.VISIBLE
        }
        if (prefs.mode == "direct") rbDirect.isChecked = true else rbHa.isChecked = true
        showMode()
        group.setOnCheckedChangeListener { _, _ -> showMode() }

        save.setOnClickListener {
            val ha = rbHa.isChecked
            val url = (if (ha) haUrl else dUrl).text.toString().trim()
            if (!url.startsWith("http://") && !url.startsWith("https://")) {
                Toast.makeText(this, "The address must start with https:// or http://", Toast.LENGTH_LONG).show(); return@setOnClickListener
            }
            if ((if (ha) haToken else dKey).text.isBlank()) {
                Toast.makeText(this, if (ha) "Paste the access token" else "Enter the app key", Toast.LENGTH_LONG).show(); return@setOnClickListener
            }
            prefs.mode = if (ha) "ha" else "direct"
            prefs.haUrl = haUrl.text.toString(); prefs.haToken = haToken.text.toString()
            prefs.directUrl = dUrl.text.toString(); prefs.appKey = dKey.text.toString()
            prefs.name = name.text.toString()
            prefs.remindersOn = remind.isChecked
            ReminderWorker.schedule(this)
            finish()
        }

        // Version + manual update check
        val version = "1.0." + BuildConfig.VERSION_CODE
        root.addView(note("Baby Feeds $version").apply { setPadding(0, px(26), 0, px(4)) })
        val updater = Updater(this)
        val upd = Button(this).apply { text = "Check for updates" }
        upd.setOnClickListener { updater.check(manual = true) }
        root.addView(upd, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, px(48)))
        updaterRef = updater

        setContentView(ScrollView(this).apply { addView(root) })
    }
}
