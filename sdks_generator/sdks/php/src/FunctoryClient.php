<?php
// Functory SDK Client - Auto-generated from OpenAPI spec.

namespace Functory\Sdk;

class FunctoryException extends \Exception {
    public int $statusCode;
    public string $detail;

    public function __construct(string $message, int $statusCode = 0, string $detail = '') {
        parent::__construct($message);
        $this->statusCode = $statusCode;
        $this->detail = $detail;
    }
}

class FunctoryClient {
    private string $apiKey;
    private string $baseUrl;
    private int $timeout;

    public function __construct(string $apiKey, string $baseUrl = 'https://api.functory.ai', int $timeout = 120) {
        $this->apiKey = $apiKey;
        $this->baseUrl = rtrim($baseUrl, '/');
        $this->timeout = $timeout;
    }

    private function request(string $method, string $path, array $query = [], ?array $body = null): mixed {
        $url = $this->baseUrl . $path;

        $filteredQuery = array_filter($query, fn($v) => $v !== null && $v !== '');
        if (!empty($filteredQuery)) {
            $url .= '?' . http_build_query($filteredQuery);
        }

        $options = [
            'http' => [
                'method' => $method,
                'header' => [
                    'X-API-Key: ' . $this->apiKey,
                    'Content-Type: application/json',
                    'Accept: application/json',
                ],
                'timeout' => $this->timeout,
                'ignore_errors' => true,
            ],
        ];

        if ($body !== null) {
            $options['http']['content'] = json_encode($body);
        }

        $context = stream_context_create($options);
        $response = file_get_contents($url, false, $context);

        // Get status code from headers
        $statusCode = 0;
        if (isset($http_response_header[0])) {
            preg_match('/HTTP\/\d\.\d\s+(\d+)/', $http_response_header[0], $matches);
            $statusCode = (int)($matches[1] ?? 0);
        }

        if ($statusCode >= 400) {
            $detail = '';
            $data = json_decode($response, true);
            if (isset($data['detail'])) {
                $detail = $data['detail'];
            }
            throw new FunctoryException("API error: $statusCode", $statusCode, $detail);
        }

        return json_decode($response, true);
    }

    /** Get token balance */
    public function gettokensbalance(): TokensBalanceResponse {
        $path = "/api/v0/tokens";
        $data = $this->request("GET", $path, [], null);
        return new TokensBalanceResponse($data);
    }

    /** Search functions */
    public function searchfunctions(?string $q_ = null, ?string $namespace_ = null, ?string $visibility_ = null): SearchResponse {
        $path = "/api/v0/search";
        $query = ['q' => $q_, 'namespace' => $namespace_, 'visibility' => $visibility_];
        $data = $this->request("GET", $path, $query, null);
        return new SearchResponse($data);
    }

    /** Manifest + description */
    public function getfunctioninfobyname(string $namespace_, string $name_, ?string $version_ = null): FunctionInfo {
        $path = "/api/v0/func/{$namespace_}/{$name_}/infos";
        $query = ['version' => $version_];
        $data = $this->request("GET", $path, $query, null);
        return new FunctionInfo($data);
    }

    /** Run by namespace/name (simplified) */
    public function runfunctionbyname(string $namespace_, string $name_, array $inputs): RunResult {
        $path = "/api/v0/func/{$namespace_}/{$name_}/run";
        $data = $this->request("POST", $path, [], ['inputs' => $inputs]);
        return new RunResult($data);
    }

}
