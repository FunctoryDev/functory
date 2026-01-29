// Functory SDK Models - Auto-generated from OpenAPI spec.
using System;
using System.Text.Json.Serialization;
using System.Collections.Generic;

namespace FunctorySdk
{
    public enum Visibility
    {
        [JsonPropertyName("private")] Private,
        [JsonPropertyName("monetized")] Monetized,
        [JsonPropertyName("open_source")] OpenSource,
        [JsonPropertyName("source_available")] SourceAvailable
    }

    public enum RunStatus
    {
        [JsonPropertyName("queued")] Queued,
        [JsonPropertyName("running")] Running,
        [JsonPropertyName("completed")] Completed,
        [JsonPropertyName("failed")] Failed,
        [JsonPropertyName("canceled")] Canceled
    }

    public class TokensBalanceResponse
    {
        [JsonPropertyName("balance")]
        public long Balance { get; set; }

    }

    public class SearchResponse
    {
        [JsonPropertyName("items")]
        public List<FunctionSummary> Items { get; set; }

    }

    public class FunctionSummary
    {
        [JsonPropertyName("id")]
        public string Id { get; set; }

        [JsonPropertyName("namespace")]
        public string Namespace { get; set; }

        [JsonPropertyName("name")]
        public string Name { get; set; }

        [JsonPropertyName("visibility")]
        public Visibility Visibility { get; set; }

        [JsonPropertyName("created_at")]
        public DateTime CreatedAt { get; set; }

        [JsonPropertyName("tenant_id")]
        public string TenantId { get; set; }

        [JsonPropertyName("description")]
        public string Description { get; set; }

        [JsonPropertyName("keywords")]
        public List<object> Keywords { get; set; }

    }

    public class FunctionInfo
    {
        [JsonPropertyName("function_id")]
        public string FunctionId { get; set; }

        [JsonPropertyName("namespace")]
        public string Namespace { get; set; }

        [JsonPropertyName("name")]
        public string Name { get; set; }

        [JsonPropertyName("visibility")]
        public Visibility Visibility { get; set; }

        [JsonPropertyName("version")]
        public string Version { get; set; }

        [JsonPropertyName("description")]
        public string Description { get; set; }

        [JsonPropertyName("manifest")]
        public Dictionary<string, object> Manifest { get; set; }

    }

    public class RunByNameRequest
    {
        [JsonPropertyName("inputs")]
        public Dictionary<string, object> Inputs { get; set; }

    }

    public class RunResult
    {
        [JsonPropertyName("run_id")]
        public string RunId { get; set; }

        [JsonPropertyName("status")]
        public RunStatus Status { get; set; }

        [JsonPropertyName("result")]
        public Dictionary<string, object> Result { get; set; }

        [JsonPropertyName("stdout")]
        public string Stdout { get; set; }

        [JsonPropertyName("stderr")]
        public string Stderr { get; set; }

        [JsonPropertyName("started_at")]
        public DateTime? StartedAt { get; set; }

        [JsonPropertyName("finished_at")]
        public DateTime? FinishedAt { get; set; }

        [JsonPropertyName("billed_seconds")]
        public double? BilledSeconds { get; set; }

    }

}
