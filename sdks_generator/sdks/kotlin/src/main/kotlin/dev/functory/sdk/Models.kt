package dev.functory.sdk

import kotlinx.serialization.*
import kotlinx.serialization.json.*

@Serializable
enum class Visibility {
    @SerialName("private") PRIVATE,
    @SerialName("monetized") MONETIZED,
    @SerialName("open_source") OPEN_SOURCE,
    @SerialName("source_available") SOURCE_AVAILABLE
}

@Serializable
enum class RunStatus {
    @SerialName("queued") QUEUED,
    @SerialName("running") RUNNING,
    @SerialName("completed") COMPLETED,
    @SerialName("failed") FAILED,
    @SerialName("canceled") CANCELED
}

@Serializable
data class TokensBalanceResponse(
    @SerialName("balance") val balance: Long
)

@Serializable
data class SearchResponse(
    @SerialName("items") val items: List<FunctionSummary>
)

@Serializable
data class FunctionSummary(
    @SerialName("id") val id: String,
    @SerialName("namespace") val namespace: String,
    @SerialName("name") val name: String,
    @SerialName("visibility") val visibility: Visibility,
    @SerialName("created_at") val createdAt: String,
    @SerialName("tenant_id") val tenantId: String,
    @SerialName("description") val description: String? = null,
    @SerialName("keywords") val keywords: List<Any>? = null
)

@Serializable
data class FunctionInfo(
    @SerialName("function_id") val functionId: String,
    @SerialName("namespace") val namespace: String,
    @SerialName("name") val name: String,
    @SerialName("visibility") val visibility: Visibility,
    @SerialName("version") val version: String? = null,
    @SerialName("description") val description: String? = null,
    @SerialName("manifest") val manifest: Map<String, Any>? = null
)

@Serializable
data class RunByNameRequest(
    @SerialName("inputs") val inputs: Map<String, Any>
)

@Serializable
data class RunResult(
    @SerialName("run_id") val runId: String,
    @SerialName("status") val status: RunStatus,
    @SerialName("result") val result: Map<String, Any>? = null,
    @SerialName("stdout") val stdout: String? = null,
    @SerialName("stderr") val stderr: String? = null,
    @SerialName("started_at") val startedAt: String? = null,
    @SerialName("finished_at") val finishedAt: String? = null,
    @SerialName("billed_seconds") val billedSeconds: Double? = null
)

