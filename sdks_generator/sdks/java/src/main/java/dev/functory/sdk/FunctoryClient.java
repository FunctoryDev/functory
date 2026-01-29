package dev.functory.sdk;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.DeserializationFeature;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;
import java.util.*;

public class FunctoryClient {
    private final HttpClient client;
    private final String baseUrl;
    private final String apiKey;
    private final ObjectMapper mapper;

    public FunctoryClient(String apiKey) {
        this(apiKey, "https://api.functory.ai");
    }

    public FunctoryClient(String apiKey, String baseUrl) {
        this.apiKey = apiKey;
        this.baseUrl = baseUrl.replaceAll("/$", "");
        this.client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(120))
            .build();
        this.mapper = new ObjectMapper()
            .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false);
    }

    private <T> T request(String method, String path, Map<String, String> query, Object body, Class<T> responseType) throws Exception {
        StringBuilder url = new StringBuilder(baseUrl + path);
        if (query != null && !query.isEmpty()) {
            url.append("?");
            query.entrySet().stream()
                .filter(e -> e.getValue() != null && !e.getValue().isEmpty())
                .forEach(e -> url.append(e.getKey()).append("=").append(e.getValue()).append("&"));
        }

        HttpRequest.Builder reqBuilder = HttpRequest.newBuilder()
            .uri(URI.create(url.toString()))
            .header("X-API-Key", apiKey)
            .header("Content-Type", "application/json")
            .timeout(Duration.ofSeconds(120));

        if ("POST".equals(method) && body != null) {
            reqBuilder.POST(HttpRequest.BodyPublishers.ofString(mapper.writeValueAsString(body)));
        } else {
            reqBuilder.GET();
        }

        HttpResponse<String> response = client.send(reqBuilder.build(), HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() >= 400) {
            String detail = "";
            try {
                Map<?, ?> err = mapper.readValue(response.body(), Map.class);
                detail = (String) err.getOrDefault("detail", "");
            } catch (Exception ignored) {}
            throw new FunctoryException("API error: " + response.statusCode(), response.statusCode(), detail);
        }

        return mapper.readValue(response.body(), responseType);
    }

    /** Get token balance */
    public TokensBalanceResponse gettokensbalance() throws Exception {
        String path = "/api/v0/tokens";
        return request("GET", path, null, null, TokensBalanceResponse.class);
    }

    /** Search functions */
    public SearchResponse searchfunctions(String q, String namespace, String visibility) throws Exception {
        String path = "/api/v0/search";
        Map<String, String> query = new HashMap<>();
        query.put("q", q);
        query.put("namespace", namespace);
        query.put("visibility", visibility);
        return request("GET", path, query, null, SearchResponse.class);
    }

    /** Manifest + description */
    public FunctionInfo getfunctioninfobyname(String namespace, String name, String version) throws Exception {
        String path = "/api/v0/func/" + namespace + "/" + name + "/infos";
        Map<String, String> query = new HashMap<>();
        query.put("version", version);
        return request("GET", path, query, null, FunctionInfo.class);
    }

    /** Run by namespace/name (simplified) */
    public RunResult runfunctionbyname(String namespace, String name, Map<String, Object> inputs) throws Exception {
        String path = "/api/v0/func/" + namespace + "/" + name + "/run";
        return request("POST", path, null, Map.of("inputs", inputs), RunResult.class);
    }

}
