// Functory SDK Models - Auto-generated from OpenAPI spec.
import Foundation

public enum Visibility: String, Codable {
    case `private` = "private"
    case monetized = "monetized"
    case openSource = "open_source"
    case sourceAvailable = "source_available"
}

public enum RunStatus: String, Codable {
    case queued = "queued"
    case running = "running"
    case completed = "completed"
    case failed = "failed"
    case canceled = "canceled"
}

public struct TokensBalanceResponse: Codable {
    public let balance: Int64

    enum CodingKeys: String, CodingKey {
        case balance = "balance"
    }
}

public struct SearchResponse: Codable {
    public let items: [FunctionSummary]

    enum CodingKeys: String, CodingKey {
        case items = "items"
    }
}

public struct FunctionSummary: Codable {
    public let id: String
    public let namespace: String
    public let name: String
    public let visibility: Visibility
    public let createdAt: String
    public let tenantId: String
    public let description: String?
    public let keywords: [Any]?

    enum CodingKeys: String, CodingKey {
        case id = "id"
        case namespace = "namespace"
        case name = "name"
        case visibility = "visibility"
        case createdAt = "created_at"
        case tenantId = "tenant_id"
        case description = "description"
        case keywords = "keywords"
    }
}

public struct FunctionInfo: Codable {
    public let functionId: String
    public let namespace: String
    public let name: String
    public let visibility: Visibility
    public let version: String?
    public let description: String?
    public let manifest: [String: Any]?

    enum CodingKeys: String, CodingKey {
        case functionId = "function_id"
        case namespace = "namespace"
        case name = "name"
        case visibility = "visibility"
        case version = "version"
        case description = "description"
        case manifest = "manifest"
    }
}

public struct RunByNameRequest: Codable {
    public let inputs: [String: Any]

    enum CodingKeys: String, CodingKey {
        case inputs = "inputs"
    }
}

public struct RunResult: Codable {
    public let runId: String
    public let status: RunStatus
    public let result: [String: Any]?
    public let stdout: String?
    public let stderr: String?
    public let startedAt: String?
    public let finishedAt: String?
    public let billedSeconds: Double?

    enum CodingKeys: String, CodingKey {
        case runId = "run_id"
        case status = "status"
        case result = "result"
        case stdout = "stdout"
        case stderr = "stderr"
        case startedAt = "started_at"
        case finishedAt = "finished_at"
        case billedSeconds = "billed_seconds"
    }
}

