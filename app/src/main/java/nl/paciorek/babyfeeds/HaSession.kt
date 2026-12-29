package nl.paciorek.babyfeeds

import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/**
 * Opens add-on ingress sessions the way the Home Assistant frontend does: over the
 * WebSocket API ("supervisor/api"). This route is open to non-admin users for
 * ingress sessions, so every family member can use their own HA account.
 */
class HaSession(private val baseUrl: String, private val token: String) {

    open class HaError(message: String) : Exception(message)

    /** The token doesn't work (any more). */
    class Refused(message: String) : HaError(message)

    private val wsUrl: String = baseUrl
        .replaceFirst(Regex("^https://", RegexOption.IGNORE_CASE), "wss://")
        .replaceFirst(Regex("^http://", RegexOption.IGNORE_CASE), "ws://") + "/api/websocket"

    /** Thrown when this Home Assistant doesn't know a command (older version). */
    class UnknownCommand : Exception("unknown command")

    /** One supervisor/api call (admin users only). */
    private fun supervisor(endpoint: String, method: String, data: JSONObject? = null): JSONObject {
        val call = JSONObject().put("type", "supervisor/api").put("endpoint", endpoint).put("method", method)
        if (data != null) call.put("data", data)
        return command(call)
    }

    /**
     * The add-on panel commands Home Assistant offers to every user (admin or not), as long as the
     * add-on is shown in the sidebar and not limited to admins. Older versions don't have them.
     */
    private fun <T> panelOr(panelCall: () -> T, adminCall: () -> T): T =
        try { panelCall() } catch (e: UnknownCommand) { adminCall() }

    /** One WebSocket command on its own short-lived connection. */
    private fun command(call: JSONObject): JSONObject {
        val done = CountDownLatch(1)
        var result: JSONObject? = null
        var failure: String? = null
        var refused = false

        val listener = object : WebSocketListener() {
            override fun onMessage(webSocket: WebSocket, text: String) {
                val msg = JSONObject(text)
                when (msg.optString("type")) {
                    "auth_required" -> webSocket.send(JSONObject().put("type", "auth").put("access_token", token).toString())
                    "auth_invalid" -> {
                        refused = true
                        failure = "Home Assistant refused the token. Create a new long-lived token in your Home Assistant profile."
                        webSocket.close(1000, null); done.countDown()
                    }
                    "auth_ok" -> webSocket.send(JSONObject(call.toString()).put("id", 1).toString())
                    "result" -> if (msg.optInt("id") == 1) {
                        if (msg.optBoolean("success")) {
                            result = msg.optJSONObject("result") ?: JSONObject()
                        } else {
                            val err = msg.optJSONObject("error")
                            failure = when (err?.optString("code")) {
                                "unknown_command" -> UNKNOWN
                                "unauthorized" -> "This Home Assistant user isn't allowed to open the add-on. " +
                                    "In Home Assistant: Settings → Add-ons → Baby Feed Bot → switch on \"Show in sidebar\"."
                                else -> "Home Assistant: " + (err?.optString("message") ?: "request failed")
                            }
                        }
                        webSocket.close(1000, null); done.countDown()
                    }
                }
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                if (done.count > 0) {
                    failure = when (response?.code) {
                        404 -> "Not found on this address (404). Check the Home Assistant URL."
                        null -> "Can't reach Home Assistant: ${t.message ?: "connection failed"}"
                        else -> "Home Assistant answered ${response.code}."
                    }
                    done.countDown()
                }
            }
        }

        val ws = client.newWebSocket(Request.Builder().url(wsUrl).build(), listener)
        if (!done.await(20, TimeUnit.SECONDS)) {
            ws.cancel()
            throw HaError("Home Assistant didn't answer in time.")
        }
        failure?.let { if (it == UNKNOWN) throw UnknownCommand() else if (refused) throw Refused(it) else throw HaError(it) }
        return result ?: JSONObject()
    }

    /** Current ingress path of the add-on, or null if this user may not look it up. */
    fun lookupIngressPath(slug: String): String? = try {
        panelOr(
            { command(JSONObject().put("type", "supervisor/ingress/info").put("slug", slug)) },
            { supervisor("/addons/$slug/info", "get") },
        ).optString("ingress_url").takeIf { it.isNotBlank() }
    } catch (e: Exception) {
        null
    }

    /** New ingress session id. */
    fun createSession(slug: String = Prefs.ADDON_SLUG): String =
        panelOr(
            { command(JSONObject().put("type", "supervisor/ingress/session").put("slug", slug)) },
            { supervisor("/ingress/session", "post") },
        ).optString("session").takeIf { it.isNotBlank() }
            ?: throw HaError("Home Assistant didn't return an ingress session.")

    /** Keeps a session alive; false means it expired. */
    fun validate(session: String): Boolean = try {
        panelOr(
            { command(JSONObject().put("type", "supervisor/ingress/validate_session").put("session", session)) },
            { supervisor("/ingress/validate_session", "post", JSONObject().put("session", session)) },
        )
        true
    } catch (e: Exception) {
        false
    }

    companion object {
        private const val UNKNOWN = "\u0000unknown"
        private val client: OkHttpClient = OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(25, TimeUnit.SECONDS)
            .build()
    }
}
