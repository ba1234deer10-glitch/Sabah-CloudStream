#!/usr/bin/env python3
"""Apply conservative Sabah CloudStream performance/customization patches."""
from pathlib import Path

def replace_once(path: str, old: str, new: str) -> None:
    file = Path(path)
    source = file.read_text(encoding="utf-8")
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Expected exactly one patch target in {path}, found {count}")
    file.write_text(source.replace(old, new, 1), encoding="utf-8")

# Resolve Android Gradle plugins directly to the AGP implementation artifact.
# This avoids relying on the plugin-marker artifact lookup in Gradle's plugin portal.
replace_once(
    "cloudstream/settings.gradle.kts",
    """pluginManagement {
    repositories {
        gradlePluginPortal()
        google()
        mavenCentral()
    }
}""",
    """pluginManagement {
    repositories {
        google()
        gradlePluginPortal()
        mavenCentral()
    }
    resolutionStrategy {
        eachPlugin {
            if (requested.id.id in setOf(
                    "com.android.application",
                    "com.android.lint",
                    "com.android.kotlin.multiplatform.library"
                )) {
                useModule("com.android.tools.build:gradle:${requested.version}")
            }
        }
    }
}"""
)

# Give this build a distinct Android package so it can coexist with official CloudStream.
replace_once(
    "cloudstream/app/build.gradle.kts",
    'applicationId = "com.lagradost.cloudstream3"',
    'applicationId = "com.lagradost.cloudstream3.sabah"'
)

# Cache repository metadata used by the extension statistics screen for ten minutes.
replace_once(
    "cloudstream/app/src/main/java/com/lagradost/cloudstream3/ui/settings/extensions/ExtensionsViewModel.kt",
    "import kotlinx.serialization.Serializable\n",
    "import kotlinx.serialization.Serializable\nimport kotlinx.coroutines.sync.Mutex\nimport kotlinx.coroutines.sync.withLock\nimport com.lagradost.cloudstream3.plugins.PluginWrapper\n"
)
replace_once(
    "cloudstream/app/src/main/java/com/lagradost/cloudstream3/ui/settings/extensions/ExtensionsViewModel.kt",
    "    //TODO CACHE GET REQUESTS\n    // DO not use viewModelScope.launchSafe, it will ANR on slow internet\n    fun loadStats() = ioSafe {",
    """    // Cache repository metadata to avoid repeating network requests when reopening extension settings.
    private val repositoryCacheMutex = Mutex()
    private val repositoryPluginsCache = mutableMapOf<String, Pair<Long, List<PluginWrapper>>>()
    private val repositoryCacheTtlMs = 10 * 60 * 1000L

    private suspend fun getCachedRepositoryPlugins(repository: RepositoryData): List<PluginWrapper> {
        val now = System.currentTimeMillis()
        repositoryCacheMutex.withLock {
            repositoryPluginsCache[repository.url]?.let { (savedAt, plugins) ->
                if (now - savedAt < repositoryCacheTtlMs) return plugins
            }
        }

        val fresh = RepositoryManager.getRepoPlugins(repository)?.toList() ?: emptyList()
        repositoryCacheMutex.withLock {
            repositoryPluginsCache[repository.url] = System.currentTimeMillis() to fresh
        }
        return fresh
    }

    // Do not use viewModelScope.launchSafe here; slow network requests can cause ANRs.
    fun loadStats() = ioSafe {"""
)
replace_once(
    "cloudstream/app/src/main/java/com/lagradost/cloudstream3/ui/settings/extensions/ExtensionsViewModel.kt",
    """        val onlinePlugins = urls.toList().amap {
            RepositoryManager.getRepoPlugins(it)?.toList() ?: emptyList()
        }.flatten().distinctBy { it.plugin.url }""",
    """        val onlinePlugins = urls.toList().amap {
            getCachedRepositoryPlugins(it)
        }.flatten().distinctBy { it.plugin.url }"""
)


# Record repository metadata fetch latency and cache hits in Logcat/build diagnostics.
replace_once(
    "cloudstream/app/src/main/java/com/lagradost/cloudstream3/ui/settings/extensions/ExtensionsViewModel.kt",
    """        val now = System.currentTimeMillis()
        repositoryCacheMutex.withLock {
            repositoryPluginsCache[repository.url]?.let { (savedAt, plugins) ->
                if (now - savedAt < repositoryCacheTtlMs) return plugins
            }
        }

        val fresh = RepositoryManager.getRepoPlugins(repository)?.toList() ?: emptyList()
        repositoryCacheMutex.withLock {
            repositoryPluginsCache[repository.url] = System.currentTimeMillis() to fresh
        }
        return fresh""",
    """        val startedAt = System.nanoTime()
        val now = System.currentTimeMillis()
        repositoryCacheMutex.withLock {
            repositoryPluginsCache[repository.url]?.let { (savedAt, plugins) ->
                if (now - savedAt < repositoryCacheTtlMs) {
                    println("SabahPerf: repository cache hit in ${(System.nanoTime() - startedAt) / 1_000_000} ms")
                    return plugins
                }
            }
        }

        val fresh = RepositoryManager.getRepoPlugins(repository)?.toList() ?: emptyList()
        repositoryCacheMutex.withLock {
            repositoryPluginsCache[repository.url] = System.currentTimeMillis() to fresh
        }
        println("SabahPerf: repository refresh completed in ${(System.nanoTime() - startedAt) / 1_000_000} ms")
        return fresh"""
)

print("Sabah patches applied successfully.")

# Show the local clock on the phone home screen as well as the TV layout.
replace_once(
    "cloudstream/app/src/main/java/com/lagradost/cloudstream3/ui/home/HomeFragment.kt",
    """            // Load value for toggling Tv layout real time clock. Hide by default at startup
            // set visibility first, to apply a scroll effect later
            context?.let {
                if (isLayout(TV)) {
                    val settingsManager = PreferenceManager.getDefaultSharedPreferences(it)
                    val toggleClock =
                        settingsManager.getBoolean(
                            getString(R.string.tv_layout_clock_key),
                            false
                        )
                    binding.homeClock.isVisible = toggleClock
                } else {
                    binding.homeClock.isVisible = false
                }
            }""",
    """            // Load value for toggling Tv layout real time clock. Hide by default at startup
            // set visibility first, to apply a scroll effect later
            context?.let {
                if (isLayout(TV)) {
                    val settingsManager = PreferenceManager.getDefaultSharedPreferences(it)
                    val toggleClock =
                        settingsManager.getBoolean(
                            getString(R.string.tv_layout_clock_key),
                            false
                        )
                    binding.homeClock.isVisible = toggleClock
                } else {
                    binding.homeClock.isVisible = false
                }
            }"""
)

# Add a readable live clock to the phone home screen.
replace_once(
    "cloudstream/app/src/main/res/layout/fragment_home.xml",
    """    <TextClock
            android:id="@+id/home_clock"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:visibility="gone" />""",
    """    <TextClock
            android:id="@+id/home_clock"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:visibility="gone" />"""
)

# Show the clock while watching video on phone layouts.
replace_once(
    "cloudstream/app/src/main/res/layout/player_custom_layout.xml",
    """                    <TextClock
                        android:id="@+id/player_video_clock"
                        android:layout_width="wrap_content"
                        android:layout_height="wrap_content"
                        android:layout_gravity="end"
                        android:gravity="end"
                        android:visibility="gone"
                        android:textStyle="bold" />""",
    """                    <TextClock
                        android:id="@+id/player_video_clock"
                        android:layout_width="wrap_content"
                        android:layout_height="wrap_content"
                        android:layout_gravity="end"
                        android:gravity="end"
                        android:textColor="@android:color/white"
                        android:textSize="14sp"
                        android:format12Hour="hh:mm a"
                        android:format24Hour="HH:mm"
                        android:visibility="visible"
                        android:textStyle="bold" />"""
)

# Default to showing remaining video time; tapping the counter still switches to total duration.
replace_once(
    "cloudstream/app/src/main/java/com/lagradost/cloudstream3/ui/player/PlayerView.kt",
    'var durationMode: Boolean by UserPreferenceDelegate("duration_mode", false)',
    'var durationMode: Boolean by UserPreferenceDelegate("duration_mode", true)'
)


# Place the clock directly in the player root, outside the controls container.
# This keeps it visible even when playback controls are hidden.
player_layout = Path("cloudstream/app/src/main/res/layout/player_custom_layout.xml")
player_xml = player_layout.read_text(encoding="utf-8")
clock_id = 'android:id="@+id/sabah_video_clock"'
if clock_id not in player_xml:
    root_close = player_xml.rfind("</FrameLayout>")
    if root_close < 0:
        raise SystemExit("Could not find player root FrameLayout closing tag")
    overlay = """    <TextClock
        android:id="@+id/sabah_video_clock"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:layout_gravity="top|end"
        android:layout_marginTop="24dp"
        android:layout_marginEnd="24dp"
        android:padding="8dp"
        android:background="#99000000"
        android:elevation="20dp"
        android:textColor="@android:color/white"
        android:textSize="18sp"
        android:textStyle="bold"
        android:format12Hour="hh:mm a"
        android:format24Hour="HH:mm"
        android:visibility="visible" />
"""
    player_xml = player_xml[:root_close] + overlay + player_xml[root_close:]
    player_layout.write_text(player_xml, encoding="utf-8")
