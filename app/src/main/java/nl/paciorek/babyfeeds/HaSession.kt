package nl.paciorek.babyfeeds

import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/**
 * Signs in to Home Assistant's add-on ingress with a long-lived token, the same
 * way the Home Assistant frontend does, so the add-on's screens open directly.
 */
class HaSession(private val baseUrl: String, private val token: String) {

    class HaError(message: String) : Exception(message)

    private fun call(method: String, path: String, body: String? = null): JSONObject {
        val conn = (URL(baseUrl + path).openConnection() as HttpURLConnection).apply {
            requestMethod = method
            connectTimeout = 15000
            readTimeout = 15000
            setRequestProperty("Authorization", "Bearer $token")
            setRequestProperty("Content-Type", "application/json")
            if (body != null) {
                doOutput = true
                outputStream.use { it.write(body.toByteArray()) }
            }
        }
        try {
            val code = conn.responseCode
            val text = (if (code in 200..299) conn.inputStream else conn.errorStream)
                ?.bufferedReader()?.use { it.readText() } ?: ""
            when (code) {
                in 200..299 -> return if (text.isBlank()) JSONObject() else JSONObject(text)
                401 -> throw HaError("Home Assistant refused the token (401). Create a new long-lived token in your Home Assistant profile.")
                403 -> throw HaError("This Home Assistant user isn't allowed to open the add-on (403).")
                404 -> throw HaError("Not found on this address (404). Check the Home Assistant URL.")
                else -> throw HaError("Home Assistant answered $code.")
            }
        } finally {
            conn.disconnect()
        }
    }

    /** Current ingress path of the add-on, or null if this user may not look it up. */
    fun lookupIngressPath(slug: String): String? = try {
        call("GET", "/api/hassio/addons/$slug/info").optJSONObject("data")?.optString("ingress_url")?.takeIf { it.isNotBlank() }
    } catch (e: Exception) {
        null
    }

    /** New ingress session id. */
    fun createSession(): String {
        val data = call("POST", "/api/hassio/ingress/session", "{}").optJSONObject("data")
        return data?.optString("session")?.takeIf { it.isNotBlank() }
            ?: throw HaError("Home Assistant didn't return an ingress session.")
    }

    /** Keeps a session alive; false means it expired. */
    fun validate(session: String): Boolean = try {
        call("POST", "/api/hassio/ingress/validate_session", JSONObject().put("session", session).toString())
        true
    } catch (e: Exception) {
        false
    }
}
