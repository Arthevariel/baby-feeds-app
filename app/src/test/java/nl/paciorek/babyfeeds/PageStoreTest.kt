package nl.paciorek.babyfeeds

import android.app.Application
import androidx.test.core.app.ApplicationProvider
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.io.File

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class PageStoreTest {

    private val app: Application = ApplicationProvider.getApplicationContext()
    private val store = PageStore(app)
    private val server = mutableMapOf("index.html" to "page 1", "img/a.png" to "a", "img/b.png" to "b")
    private val asked = mutableListOf<String>()

    private fun list() = """{"files":{${server.entries.joinToString { (k, v) -> "\"$k\":\"${PageStore.sha256(v.toByteArray())}\"" }}}}"""
    private fun sync(etag: String) = store.sync(list(), etag) { asked += it; server[it]!!.toByteArray() }

    @Before fun setUp() = store.openFor("home|token")

    @Test fun onlyChangedFilesAreDownloadedAndTheOldVersionStaysUntilItIsLeft() {
        val first = sync("1")
        assertEquals(3, asked.size); asked.clear()
        server["index.html"] = "page 2"
        val second = sync("2")
        assertEquals(listOf("index.html"), asked)
        store.tidy(first)
        assertArrayEquals("page 1".toByteArray(), store.bytes(first, "index.html"))
        store.tidy(second)
        assertNull(store.bytes(first, "index.html"))
        assertEquals("2", store.copy()!!.etag)
        assertArrayEquals("a".toByteArray(), store.bytes(second, "img/a.png"))
    }

    @Test fun aBrokenDownloadKeepsThePreviousVersion() {
        sync("1")
        server["index.html"] = "page 2"
        assertTrue(runCatching { store.sync(list(), "2") { "half a pa".toByteArray() } }.isFailure)
        assertEquals("1", store.copy()!!.etag)
        assertTrue(runCatching { store.sync("""{"files":{"index.html":"../../key"}}""", "3") { ByteArray(0) } }.isFailure)
        assertEquals("1", store.copy()!!.etag)
    }

    @Test fun otherSettingsNeverSeeTheOldData() {
        sync("1"); store.state = "{}"; store.keepSession("abc")
        PageStore(app).apply { openFor("home|token"); assertNotNull(copy()); assertEquals("{}", state); assertEquals("abc", session(60_000)!!.id) }
        PageStore(app).apply { openFor("home|other token"); assertNull(copy()); assertNull(state); assertNull(session(60_000)) }
        assertTrue(File(app.noBackupFilesDir, "page").walk().none { it.isFile && it.name != "key" })
    }

    @Test fun anOldSessionIsNotReused() {
        store.keepSession("abc")
        assertNull(store.session(-1))
        store.dropSession()
        assertNull(store.session(60_000))
    }
}
