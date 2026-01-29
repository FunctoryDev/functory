// Functory SDK Client - Auto-generated from OpenAPI spec.
#pragma once

#include <string>
#include <map>
#include <stdexcept>
#include <curl/curl.h>
#include <nlohmann/json.hpp>
#include "types.hpp"

namespace functory {

class FunctoryException : public std::runtime_error {
public:
    int status_code;
    std::string detail;

    FunctoryException(const std::string& msg, int code = 0, const std::string& det = "")
        : std::runtime_error(msg), status_code(code), detail(det) {}
};

class Client {
private:
    std::string api_key_;
    std::string base_url_;

    static size_t write_callback(char* ptr, size_t size, size_t nmemb, std::string* data) {
        data->append(ptr, size * nmemb);
        return size * nmemb;
    }

    nlohmann::json request(const std::string& method, const std::string& path,
                           const std::map<std::string, std::string>& query = {},
                           const nlohmann::json* body = nullptr) {
        CURL* curl = curl_easy_init();
        if (!curl) throw FunctoryException("Failed to init curl");

        std::string url = base_url_ + path;
        if (!query.empty()) {
            url += "?";
            for (const auto& [k, v] : query) {
                if (!v.empty()) {
                    char* escaped = curl_easy_escape(curl, v.c_str(), v.length());
                    url += k + "=" + escaped + "&";
                    curl_free(escaped);
                }
            }
        }

        std::string response_body;
        struct curl_slist* headers = nullptr;
        headers = curl_slist_append(headers, ("X-API-Key: " + api_key_).c_str());
        headers = curl_slist_append(headers, "Content-Type: application/json");

        curl_easy_setopt(curl, CURLOPT_URL, url.c_str());
        curl_easy_setopt(curl, CURLOPT_HTTPHEADER, headers);
        curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, write_callback);
        curl_easy_setopt(curl, CURLOPT_WRITEDATA, &response_body);
        curl_easy_setopt(curl, CURLOPT_TIMEOUT, 120L);

        if (method == "POST" && body) {
            std::string body_str = body->dump();
            curl_easy_setopt(curl, CURLOPT_POSTFIELDS, body_str.c_str());
        }

        CURLcode res = curl_easy_perform(curl);
        long status_code = 0;
        curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, &status_code);

        curl_slist_free_all(headers);
        curl_easy_cleanup(curl);

        if (res != CURLE_OK) {
            throw FunctoryException("HTTP error: " + std::string(curl_easy_strerror(res)));
        }

        auto json = nlohmann::json::parse(response_body);
        if (status_code >= 400) {
            std::string detail = json.value("detail", "");
            throw FunctoryException("API error: " + std::to_string(status_code), status_code, detail);
        }

        return json;
    }

public:
    Client(const std::string& api_key, const std::string& base_url = "https://api.functory.ai")
        : api_key_(api_key), base_url_(base_url) {
        if (base_url_.back() == '/') base_url_.pop_back();
    }

    /** Get token balance */
    TokensBalanceResponse get_tokens_balance() {
        std::string path = "/api/v0/tokens";
        auto json = request("GET", path, {}, nullptr);
        return json.get<TokensBalanceResponse>();
    }

    /** Search functions */
    SearchResponse search_functions(const std::string& q = "", const std::string& namespace_ = "", const std::string& visibility = "") {
        std::string path = "/api/v0/search";
        std::map<std::string, std::string> query = {
            {"q", q},
            {"namespace", namespace_},
            {"visibility", visibility},
        };
        auto json = request("GET", path, query, nullptr);
        return json.get<SearchResponse>();
    }

    /** Manifest + description */
    FunctionInfo get_function_info_by_name(const std::string& namespace_, const std::string& name, const std::string& version = "") {
        std::string path = "/api/v0/func/" + namespace_ + "/" + name + "/infos";
        std::map<std::string, std::string> query = {
            {"version", version},
        };
        auto json = request("GET", path, query, nullptr);
        return json.get<FunctionInfo>();
    }

    /** Run by namespace/name (simplified) */
    RunResult run_function_by_name(const std::string& namespace_, const std::string& name, const nlohmann::json& inputs = {}) {
        std::string path = "/api/v0/func/" + namespace_ + "/" + name + "/run";
        nlohmann::json body = {{"inputs", inputs}};
        auto json = request("POST", path, {}, &body);
        return json.get<RunResult>();
    }

}; // class Client

} // namespace functory
