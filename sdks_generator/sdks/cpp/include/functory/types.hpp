// Functory SDK Types - Auto-generated from OpenAPI spec.
#pragma once

#include <string>
#include <vector>
#include <optional>
#include <nlohmann/json.hpp>

namespace functory {

enum class Visibility {
    Private,
    Monetized,
    OpenSource,
    SourceAvailable
};

NLOHMANN_JSON_SERIALIZE_ENUM(Visibility, {
    {Visibility::Private, "private"},
    {Visibility::Monetized, "monetized"},
    {Visibility::OpenSource, "open_source"},
    {Visibility::SourceAvailable, "source_available"},
})

enum class RunStatus {
    Queued,
    Running,
    Completed,
    Failed,
    Canceled
};

NLOHMANN_JSON_SERIALIZE_ENUM(RunStatus, {
    {RunStatus::Queued, "queued"},
    {RunStatus::Running, "running"},
    {RunStatus::Completed, "completed"},
    {RunStatus::Failed, "failed"},
    {RunStatus::Canceled, "canceled"},
})

struct TokensBalanceResponse {
    int64_t balance;
};

inline void from_json(const nlohmann::json& j, TokensBalanceResponse& o) {
    if (j.contains("balance")) j.at("balance").get_to(o.balance);
}

struct SearchResponse {
    std::vector<FunctionSummary> items;
};

inline void from_json(const nlohmann::json& j, SearchResponse& o) {
    if (j.contains("items")) j.at("items").get_to(o.items);
}

struct FunctionSummary {
    std::string id;
    std::string namespace;
    std::string name;
    Visibility visibility;
    std::string created_at;
    std::string tenant_id;
    std::optional<std::string> description;
    std::optional<std::vector<nlohmann::json>> keywords;
};

inline void from_json(const nlohmann::json& j, FunctionSummary& o) {
    if (j.contains("id")) j.at("id").get_to(o.id);
    if (j.contains("namespace")) j.at("namespace").get_to(o.namespace);
    if (j.contains("name")) j.at("name").get_to(o.name);
    if (j.contains("visibility")) j.at("visibility").get_to(o.visibility);
    if (j.contains("created_at")) j.at("created_at").get_to(o.created_at);
    if (j.contains("tenant_id")) j.at("tenant_id").get_to(o.tenant_id);
    if (j.contains("description")) j.at("description").get_to(o.description);
    if (j.contains("keywords")) j.at("keywords").get_to(o.keywords);
}

struct FunctionInfo {
    std::string function_id;
    std::string namespace;
    std::string name;
    Visibility visibility;
    std::optional<std::string> version;
    std::optional<std::string> description;
    std::optional<nlohmann::json> manifest;
};

inline void from_json(const nlohmann::json& j, FunctionInfo& o) {
    if (j.contains("function_id")) j.at("function_id").get_to(o.function_id);
    if (j.contains("namespace")) j.at("namespace").get_to(o.namespace);
    if (j.contains("name")) j.at("name").get_to(o.name);
    if (j.contains("visibility")) j.at("visibility").get_to(o.visibility);
    if (j.contains("version")) j.at("version").get_to(o.version);
    if (j.contains("description")) j.at("description").get_to(o.description);
    if (j.contains("manifest")) j.at("manifest").get_to(o.manifest);
}

struct RunByNameRequest {
    nlohmann::json inputs;
};

inline void from_json(const nlohmann::json& j, RunByNameRequest& o) {
    if (j.contains("inputs")) j.at("inputs").get_to(o.inputs);
}

struct RunResult {
    std::string run_id;
    RunStatus status;
    std::optional<nlohmann::json> result;
    std::optional<std::string> stdout;
    std::optional<std::string> stderr;
    std::optional<std::string> started_at;
    std::optional<std::string> finished_at;
    std::optional<double> billed_seconds;
};

inline void from_json(const nlohmann::json& j, RunResult& o) {
    if (j.contains("run_id")) j.at("run_id").get_to(o.run_id);
    if (j.contains("status")) j.at("status").get_to(o.status);
    if (j.contains("result")) j.at("result").get_to(o.result);
    if (j.contains("stdout")) j.at("stdout").get_to(o.stdout);
    if (j.contains("stderr")) j.at("stderr").get_to(o.stderr);
    if (j.contains("started_at")) j.at("started_at").get_to(o.started_at);
    if (j.contains("finished_at")) j.at("finished_at").get_to(o.finished_at);
    if (j.contains("billed_seconds")) j.at("billed_seconds").get_to(o.billed_seconds);
}

} // namespace functory
