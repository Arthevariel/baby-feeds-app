package nl.paciorek.babyfeeds

import android.content.Context
import android.util.AtomicFile
import org.json.JSONObject
import java.io.File
import java.security.MessageDigest

/**
 * The last page, its pictures and the last Today data, kept on this phone so the app can show them before
 * it is connected. The add-on lists its files with a checksum each (assets.json); a file is only downloaded
 * when its checksum is new, and a new version is used only once all of it is here.
 *
 * This holds family data and the last session, so it lives in the app's private storage, stays out of Android's
 * backup, and is wiped when the connection settings change or Home Assistant refuses the login.
 */
class PageStore(ctx: Context) {

    /** One complete version of the page: file name → checksum. */
    class Copy(val etag: String, val files: Map<String, String>)

    class Session(val id: String, val at: Long)

    private val dir = File(ctx.noBackupFilesDir, "page")
    private val filesDir = File(dir, "files")
    private var key = ""
    private val filesLock = Any() // its own lock: downloading must not hold up reading or saving the feeds

    /** Use the copy that belongs to these connection settings; anything kept for other settings is deleted. */
    @Synchronized fun openFor(settings: String) {
        key = sha256(settings.toByteArray())
        if (read("key") == key) return
        dir.deleteRecursively()
        write("key", key)
    }

    @Synchronized fun wipe() { dir.deleteRecursively(); write("key", key) }

    /** The page as it was last stored, or null when there is no complete copy. */
    @Synchronized fun copy(): Copy? = try {
        val o = JSONObject(read("copy")!!)
        val files = parse(o.getString("list"))
        if (files.containsKey(PAGE) && files.values.all { File(filesDir, it).isFile }) Copy(o.getString("etag"), files) else null
    } catch (e: Exception) { null }

    /** Checksums are names on disk, so nothing the server calls a file can end up outside this folder. */
    fun bytes(copy: Copy, name: String): ByteArray? = try {
        copy.files[name]?.let { File(filesDir, it).readBytes() }
    } catch (e: Exception) { null }

    /** Store the version in [list] (the body of assets.json), downloading only what is new. Throws when any of it fails. */
    fun sync(list: String, etag: String, download: (String) -> ByteArray): Copy = synchronized(filesLock) {
        val forKey = key
        val files = parse(list)
        require(files.containsKey(PAGE)) { "No page in the list" }
        filesDir.mkdirs()
        for ((name, sum) in files) {
            val f = File(filesDir, sum)
            if (f.isFile) continue
            val body = download(name)
            check(sha256(body) == sum) { "$name changed while downloading" }
            val tmp = File(filesDir, "tmp")
            tmp.writeBytes(body)
            check(tmp.renameTo(f)) { "Can't store $name" }
        }
        synchronized(this) {
            check(forKey == key) { "Settings changed" }
            write("copy", JSONObject().put("etag", etag).put("list", list).toString())
        }
        Copy(etag, files)
    }

    /** Delete files that neither the stored version nor the one on screen uses. */
    fun tidy(onScreen: Copy?) {
        synchronized(filesLock) {
            val keep = (copy() ?: return).files.values + (onScreen?.files?.values ?: emptyList())
            filesDir.listFiles()?.forEach { if (it.name !in keep) it.delete() }
        }
    }

    /** The page's own copy of what it last showed (JSON text). */
    var state: String?
        @Synchronized get() = read("state")
        @Synchronized set(v) { write("state", v ?: "") }

    /** The last Home Assistant session, if it was still alive less than [maxAge] ago. */
    @Synchronized fun session(maxAge: Long): Session? {
        val (at, id) = read("session")?.split('|', limit = 2)?.takeIf { it.size == 2 } ?: return null
        val age = System.currentTimeMillis() - (at.toLongOrNull() ?: return null)
        return if (id.isNotEmpty() && age in 0..maxAge) Session(id, at.toLong()) else null
    }

    @Synchronized fun keepSession(id: String) = write("session", "${System.currentTimeMillis()}|$id")

    @Synchronized fun dropSession() = write("session", "")

    private fun read(name: String): String? = try {
        AtomicFile(File(dir, name)).readFully().toString(Charsets.UTF_8).ifEmpty { null }
    } catch (e: Exception) { null }

    private fun write(name: String, text: String) {
        dir.mkdirs()
        val f = AtomicFile(File(dir, name))
        val out = try { f.startWrite() } catch (e: Exception) { return } // storage full: just start slowly next time
        try { out.write(text.toByteArray()); f.finishWrite(out) } catch (e: Exception) { f.failWrite(out) }
    }

    companion object {
        const val PAGE = "index.html"
        private val SUM = Regex("[0-9a-f]{64}")

        private fun parse(list: String): Map<String, String> {
            val o = JSONObject(list).getJSONObject("files")
            return o.keys().asSequence().associateWith { o.getString(it).also { s -> require(SUM.matches(s)) } }
        }

        fun sha256(b: ByteArray): String = MessageDigest.getInstance("SHA-256").digest(b).joinToString("") { "%02x".format(it) }
    }
}
