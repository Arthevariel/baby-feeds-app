package nl.paciorek.babyfeeds

import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.IOException
import java.util.concurrent.TimeUnit

/**
 * Finds the add-on and a working session with as few round trips as possible: the saved address and the last
 * session are tried first, and only looked up or created again when they turn out not to work.
 */
class Connector(private val prefs: Prefs, private val store: PageStore) {

    /**
     * [base] is the add-on's address. [list] is its new file list, null when the stored copy is still the newest.
     * [legacy]: an add-on from before 1.14, which has no file list.
     */
    class Result(val base: String, val session: String?, val list: String?, val etag: String, val legacy: Boolean)

    private class Answer(val code: Int, val body: String, val etag: String)

    fun connect(): Result {
        var session: String? = null
        var answer: Answer
        if (prefs.mode == "ha") {
            val ha = HaSession(prefs.haUrl, prefs.haToken)
            val last = store.session(REUSE_MS)?.id
            session = last ?: ha.createSession()
            answer = ask(session)
            if (answer.code == 401 && last != null) { session = ha.createSession(); answer = ask(session) }
            if (!answer.ok && answer.code != 401) {
                // Not where it was last time (or this add-on has no file list): look the address up.
                val path = ha.lookupIngressPath(Prefs.ADDON_SLUG)
                if (path != null && path.trimEnd('/') != prefs.ingressPath.trimEnd('/')) { prefs.ingressPath = path; answer = ask(session) }
            }
        } else answer = ask(null)
        if (!answer.ok && answer.code != 404) {
            store.dropSession()
            throw HaSession.HaError(
                if (answer.code >= 500) "Home Assistant is there, but the Baby Feed Bot add-on isn't answering (${answer.code})."
                else "Home Assistant answered ${answer.code}.")
        }
        session?.let { store.keepSession(it) }
        return Result(base(prefs), session, answer.body.takeIf { answer.code == 200 }, answer.etag, answer.code == 404)
    }

    private val Answer.ok get() = code == 200 || code == 304

    private fun ask(session: String?): Answer {
        val req = request("assets.json", session)
        store.copy()?.let { req.header("If-None-Match", it.etag) }
        try {
            client.newCall(req.build()).execute().use { r ->
                return Answer(r.code, if (r.code == 200) r.body!!.string() else "", r.header("ETag") ?: "")
            }
        } catch (e: IOException) {
            throw HaSession.HaError("Can't reach ${if (prefs.mode == "ha") "Home Assistant" else "the add-on (is Tailscale on?)"}: ${e.message ?: "connection failed"}")
        }
    }

    /** One of the add-on's own files. */
    fun download(name: String, session: String?): ByteArray =
        client.newCall(request(name, session).build()).execute().use { r ->
            check(r.isSuccessful) { "$name: HTTP ${r.code}" }
            r.body!!.bytes()
        }

    private fun request(name: String, session: String?) = Request.Builder().url(base(prefs) + name).apply {
        if (session != null) header("Cookie", "ingress_session=$session") else header("X-App-Key", prefs.appKey)
    }

    companion object {
        /** Home Assistant drops a session after 15 minutes without a sign of life. */
        const val REUSE_MS = 10 * 60_000L

        fun base(prefs: Prefs): String =
            if (prefs.mode == "ha") prefs.haUrl + prefs.ingressPath.trimEnd('/') + "/" else prefs.directUrl + "/"

        private val client = OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(25, TimeUnit.SECONDS)
            .followRedirects(false)
            .build()
    }
}
