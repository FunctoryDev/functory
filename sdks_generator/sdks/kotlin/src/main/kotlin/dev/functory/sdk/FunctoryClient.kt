package dev.functory.sdk

import kotlinx.serialization.json.*
import kotlinx.serialization.encodeToString
import java.net.URI
import java.net.http.*
import java.time.Duration

class FunctoryException(
    message: String,
    val statusCode: Int = 0,
    val detail: String = ""
) : RuntimeException(message)

class FunctoryClient(
    private val apiKey: String,
    private val baseUrl: String = "https://api.functory.ai"
) {
    private val client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(120))
        .build()
    private val json = Json { ignoreUnknownKeys = true }

    private inline fun <reified T> request(
        method: String,
        path: String,
        query: Map<String, String?> = emptyMap(),
        body: Any? = null
    ): T {
        val queryString = query.filterValues { !it.isNullOrEmpty() }
            .entries.joinToString("&") { "${it.key}=${it.value}" }
        val url = baseUrl.trimEnd('/') + path + if (queryString.isNotEmpty()) "?$queryString" else ""

        val reqBuilder = HttpRequest.newBuilder()
            .uri(URI.create(url))
            .header("X-API-Key", apiKey)
            .header("Content-Type", "application/json")
            .timeout(Duration.ofSeconds(120))

        if (method == "POST" && body != null) {
            reqBuilder.POST(HttpRequest.BodyPublishers.ofString(json.encodeToString(body)))
        } else {
            reqBuilder.GET()
        }

        val response = client.send(reqBuilder.build(), HttpResponse.BodyHandlers.ofString())

        if (response.statusCode() >= 400) {
            val detail = try {
                json.decodeFromString<Map<String, String>>(response.body())["detail"] ?: ""
            } catch (e: Exception) { "" }
            throw FunctoryException("API error: ${response.statusCode()}", response.statusCode(), detail)
        }

        return json.decodeFromString(response.body())
    }

    /** Get token balance */
    fun gettokensbalance(): TokensBalanceResponse {
        val path = "/api/v0/tokens"
        return request("GET", path, emptyMap(), null)
    }

    /** Search functions */
    fun searchfunctions(q: String? = null, namespace: String? = null, visibility: String? = null): SearchResponse {
        val path = "/api/v0/search"
        val query = mapOf("q" to q, "namespace" to namespace, "visibility" to visibility)
        return request("GET", path, query, null)
    }

    /** Manifest + description */
    fun getfunctioninfobyname(namespace: String, name: String, version: String? = null): FunctionInfo {
        val path = "/api/v0/func/${namespace}/${name}/infos"
        val query = mapOf("version" to version)
        return request("GET", path, query, null)
    }

    /** Run by namespace/name (simplified) */
    fun runfunctionbyname(namespace: String, name: String, inputs: Map<String, Any>): RunResult {
        val path = "/api/v0/func/${namespace}/${name}/run"
        return request("POST", path, emptyMap(), mapOf("inputs" to inputs))
    }

}
