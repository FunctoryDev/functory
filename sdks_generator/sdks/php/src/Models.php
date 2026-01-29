<?php
// Functory SDK Models - Auto-generated from OpenAPI spec.

namespace Functory\Sdk;

class Visibility {
    public const PRIVATE = 'private';
    public const MONETIZED = 'monetized';
    public const OPEN_SOURCE = 'open_source';
    public const SOURCE_AVAILABLE = 'source_available';
}

class RunStatus {
    public const QUEUED = 'queued';
    public const RUNNING = 'running';
    public const COMPLETED = 'completed';
    public const FAILED = 'failed';
    public const CANCELED = 'canceled';
}

class TokensBalanceResponse {
    public ?int $balance;

    public function __construct(array $data = []) {
        $this->balance = $data["balance"] ?? null;
    }
}

class SearchResponse {
    public ?array $items;

    public function __construct(array $data = []) {
        $this->items = $data["items"] ?? null;
    }
}

class FunctionSummary {
    public ?string $id;
    public ?string $namespace;
    public ?string $name;
    public ?string $visibility;
    public ?string $createdAt;
    public ?string $tenantId;
    public ?string $description;
    public ?array $keywords;

    public function __construct(array $data = []) {
        $this->id = $data["id"] ?? null;
        $this->namespace = $data["namespace"] ?? null;
        $this->name = $data["name"] ?? null;
        $this->visibility = $data["visibility"] ?? null;
        $this->createdAt = $data["created_at"] ?? null;
        $this->tenantId = $data["tenant_id"] ?? null;
        $this->description = $data["description"] ?? null;
        $this->keywords = $data["keywords"] ?? null;
    }
}

class FunctionInfo {
    public ?string $functionId;
    public ?string $namespace;
    public ?string $name;
    public ?string $visibility;
    public ?string $version;
    public ?string $description;
    public ?array $manifest;

    public function __construct(array $data = []) {
        $this->functionId = $data["function_id"] ?? null;
        $this->namespace = $data["namespace"] ?? null;
        $this->name = $data["name"] ?? null;
        $this->visibility = $data["visibility"] ?? null;
        $this->version = $data["version"] ?? null;
        $this->description = $data["description"] ?? null;
        $this->manifest = $data["manifest"] ?? null;
    }
}

class RunByNameRequest {
    public ?array $inputs;

    public function __construct(array $data = []) {
        $this->inputs = $data["inputs"] ?? null;
    }
}

class RunResult {
    public ?string $runId;
    public ?string $status;
    public ?array $result;
    public ?string $stdout;
    public ?string $stderr;
    public ?string $startedAt;
    public ?string $finishedAt;
    public ?float $billedSeconds;

    public function __construct(array $data = []) {
        $this->runId = $data["run_id"] ?? null;
        $this->status = $data["status"] ?? null;
        $this->result = $data["result"] ?? null;
        $this->stdout = $data["stdout"] ?? null;
        $this->stderr = $data["stderr"] ?? null;
        $this->startedAt = $data["started_at"] ?? null;
        $this->finishedAt = $data["finished_at"] ?? null;
        $this->billedSeconds = $data["billed_seconds"] ?? null;
    }
}

