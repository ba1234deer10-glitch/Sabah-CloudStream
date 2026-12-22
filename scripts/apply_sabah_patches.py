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

print("Sabah patches applied successfully.")
