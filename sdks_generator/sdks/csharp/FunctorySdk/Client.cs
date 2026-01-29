// Functory SDK Client - Auto-generated from OpenAPI spec.
using System;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using System.Collections.Generic;

namespace FunctorySdk
{
    public class FunctoryException : Exception
    {
        public int StatusCode { get; }
        public string Detail { get; }

        public FunctoryException(string message, int statusCode = 0, string detail = "")
            : base(message)
        {
            StatusCode = statusCode;
            Detail = detail;
        }
    }

    public class FunctoryClient : IDisposable
    {
        private readonly HttpClient _client;
        private readonly string _baseUrl;
        private static readonly JsonSerializerOptions JsonOptions = new()
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            PropertyNameCaseInsensitive = true
        };

        public FunctoryClient(string apiKey, string baseUrl = "https://api.functory.ai")
        {
            _baseUrl = baseUrl.TrimEnd('/');
            _client = new HttpClient { Timeout = TimeSpan.FromSeconds(120) };
            _client.DefaultRequestHeaders.Add("X-API-Key", apiKey);
            _client.DefaultRequestHeaders.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
        }

        private async Task<T> RequestAsync<T>(HttpMethod method, string path, Dictionary<string, string>? query = null, object? body = null)
        {
            var url = _baseUrl + path;
            if (query != null && query.Count > 0)
            {
                var queryString = string.Join("&", query
                    .Where(kv => !string.IsNullOrEmpty(kv.Value))
                    .Select(kv => $"{Uri.EscapeDataString(kv.Key)}={Uri.EscapeDataString(kv.Value)}"));
                if (!string.IsNullOrEmpty(queryString))
                    url += "?" + queryString;
            }

            var request = new HttpRequestMessage(method, url);
            if (body != null)
            {
                request.Content = new StringContent(
                    JsonSerializer.Serialize(body, JsonOptions),
                    Encoding.UTF8,
                    "application/json");
            }

            var response = await _client.SendAsync(request);
            var content = await response.Content.ReadAsStringAsync();

            if (!response.IsSuccessStatusCode)
            {
                var detail = "";
                try
                {
                    var error = JsonSerializer.Deserialize<Dictionary<string, string>>(content);
                    detail = error?.GetValueOrDefault("detail", "") ?? "";
                }
                catch { }
                throw new FunctoryException($"API error: {(int)response.StatusCode}", (int)response.StatusCode, detail);
            }

            return JsonSerializer.Deserialize<T>(content, JsonOptions)!;
        }

        /// <summary>Get token balance</summary>
        public async Task<TokensBalanceResponse> GettokensbalanceAsync()
        {
            var path = "/api/v0/tokens";
            return await RequestAsync<TokensBalanceResponse>(HttpMethod.Get, path, null, null);
        }

        /// <summary>Search functions</summary>
        public async Task<SearchResponse> SearchfunctionsAsync(string? q = null, string? namespace_ = null, string? visibility = null)
        {
            var path = "/api/v0/search";
            var query = new Dictionary<string, string>
            {
                { "q", q ?? "" },
                { "namespace", namespace_ ?? "" },
                { "visibility", visibility ?? "" },
            };
            return await RequestAsync<SearchResponse>(HttpMethod.Get, path, query, null);
        }

        /// <summary>Manifest + description</summary>
        public async Task<FunctionInfo> GetfunctioninfobynameAsync(string namespace_, string name, string? version = null)
        {
            var path = $"/api/v0/func/{namespace_}/{name}/infos";
            var query = new Dictionary<string, string>
            {
                { "version", version ?? "" },
            };
            return await RequestAsync<FunctionInfo>(HttpMethod.Get, path, query, null);
        }

        /// <summary>Run by namespace/name (simplified)</summary>
        public async Task<RunResult> RunfunctionbynameAsync(string namespace_, string name, Dictionary<string, object> inputs)
        {
            var path = $"/api/v0/func/{namespace_}/{name}/run";
            return await RequestAsync<RunResult>(HttpMethod.Post, path, null, new { inputs });
        }

        public void Dispose()
        {
            _client.Dispose();
        }
    }
}
