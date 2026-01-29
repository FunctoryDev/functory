// Functory SDK Client - Auto-generated from OpenAPI spec.
import Foundation

public struct FunctoryError: Error {
    public let message: String
    public let statusCode: Int
    public let detail: String

    public init(message: String, statusCode: Int = 0, detail: String = "") {
        self.message = message
        self.statusCode = statusCode
        self.detail = detail
    }
}

public class FunctoryClient {
    private let apiKey: String
    private let baseUrl: String
    private let session: URLSession

    public init(apiKey: String, baseUrl: String = "https://api.functory.ai") {
        self.apiKey = apiKey
        self.baseUrl = baseUrl.hasSuffix("/") ? String(baseUrl.dropLast()) : baseUrl
        let config = URLSessionConfiguration.default
        config.timeoutIntervalForRequest = 120
        self.session = URLSession(configuration: config)
    }

    private func request<T: Decodable>(
        method: String,
        path: String,
        query: [String: String?] = [:],
        body: [String: Any]? = nil
    ) async throws -> T {
        var urlString = baseUrl + path
        let queryItems = query.compactMapValues { $0 }.filter { !$0.value.isEmpty }
        if !queryItems.isEmpty {
            let queryString = queryItems.map { "\($0.key)=\($0.value)" }.joined(separator: "&")
            urlString += "?" + queryString
        }

        guard let url = URL(string: urlString) else {
            throw FunctoryError(message: "Invalid URL")
        }

        var request = URLRequest(url: url)
        request.httpMethod = method
        request.setValue(apiKey, forHTTPHeaderField: "X-API-Key")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")

        if let body = body {
            request.httpBody = try JSONSerialization.data(withJSONObject: body)
        }

        let (data, response) = try await session.data(for: request)

        guard let httpResponse = response as? HTTPURLResponse else {
            throw FunctoryError(message: "Invalid response")
        }

        if httpResponse.statusCode >= 400 {
            var detail = ""
            if let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
                detail = json["detail"] as? String ?? ""
            }
            throw FunctoryError(message: "API error: \(httpResponse.statusCode)", statusCode: httpResponse.statusCode, detail: detail)
        }

        let decoder = JSONDecoder()
        return try decoder.decode(T.self, from: data)
    }

    /// Get token balance
    public func gettokensbalance() async throws -> TokensBalanceResponse {
        let path = "/api/v0/tokens"
        return try await request(method: "GET", path: path)
    }

    /// Search functions
    public func searchfunctions(q: String? = nil, namespace: String? = nil, visibility: String? = nil) async throws -> SearchResponse {
        let path = "/api/v0/search"
        let query: [String: String?] = ["q": q, "namespace": namespace, "visibility": visibility]
        return try await request(method: "GET", path: path, query: query)
    }

    /// Manifest + description
    public func getfunctioninfobyname(namespace: String, name: String, version: String? = nil) async throws -> FunctionInfo {
        let path = "/api/v0/func/\(namespace)/\(name)/infos"
        let query: [String: String?] = ["version": version]
        return try await request(method: "GET", path: path, query: query)
    }

    /// Run by namespace/name (simplified)
    public func runfunctionbyname(namespace: String, name: String, inputs: [String: Any]) async throws -> RunResult {
        let path = "/api/v0/func/\(namespace)/\(name)/run"
        return try await request(method: "POST", path: path, body: ["inputs": inputs])
    }

}
