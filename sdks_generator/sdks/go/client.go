package functory

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"time"
)

// FunctoryError represents an API error.
type FunctoryError struct {
	StatusCode int
	Detail     string
}

func (e *FunctoryError) Error() string {
	return fmt.Sprintf("API error %d: %s", e.StatusCode, e.Detail)
}

// Client is the Functory API client.
type Client struct {
	apiKey     string
	baseURL    string
	httpClient *http.Client
}

// ClientOption configures the client.
type ClientOption func(*Client)

// WithBaseURL sets a custom base URL.
func WithBaseURL(url string) ClientOption {
	return func(c *Client) {
		c.baseURL = url
	}
}

// WithTimeout sets the HTTP timeout.
func WithTimeout(d time.Duration) ClientOption {
	return func(c *Client) {
		c.httpClient.Timeout = d
	}
}

// WithHTTPClient sets a custom HTTP client.
func WithHTTPClient(client *http.Client) ClientOption {
	return func(c *Client) {
		c.httpClient = client
	}
}

// NewClient creates a new Functory API client.
func NewClient(apiKey string, opts ...ClientOption) *Client {
	c := &Client{
		apiKey:  apiKey,
		baseURL: "https://api.functory.ai",
		httpClient: &http.Client{
			Timeout: 120 * time.Second,
		},
	}
	for _, opt := range opts {
		opt(c)
	}
	return c
}

func (c *Client) request(ctx context.Context, method, path string, query url.Values, body interface{}, result interface{}) error {
	u := c.baseURL + path
	if len(query) > 0 {
		u += "?" + query.Encode()
	}

	var bodyReader io.Reader
	if body != nil {
		data, err := json.Marshal(body)
		if err != nil {
			return err
		}
		bodyReader = bytes.NewReader(data)
	}

	req, err := http.NewRequestWithContext(ctx, method, u, bodyReader)
	if err != nil {
		return err
	}

	req.Header.Set("X-API-Key", c.apiKey)
	req.Header.Set("Content-Type", "application/json")

	resp, err := c.httpClient.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()

	if resp.StatusCode >= 400 {
		var errResp struct {
			Detail string `json:"detail"`
		}
		json.NewDecoder(resp.Body).Decode(&errResp)
		return &FunctoryError{
			StatusCode: resp.StatusCode,
			Detail:     errResp.Detail,
		}
	}

	if result != nil {
		return json.NewDecoder(resp.Body).Decode(result)
	}
	return nil
}

// GetTokensBalance Get token balance
func (c *Client) GetTokensBalance(ctx context.Context) (*TokensBalanceResponse, error) {
	path := "/api/v0/tokens"
	query := url.Values{}
	var result TokensBalanceResponse
	err := c.request(ctx, "GET", path, query, nil, &result)
	if err != nil {
		return nil, err
	}
	return &result, nil
}

// SearchFunctions Search functions
func (c *Client) SearchFunctions(ctx context.Context, q string, namespace string, visibility string) (*SearchResponse, error) {
	path := "/api/v0/search"
	query := url.Values{}
	if q != "" {
		query.Set("q", q)
	}
	if namespace != "" {
		query.Set("namespace", namespace)
	}
	if visibility != "" {
		query.Set("visibility", visibility)
	}
	var result SearchResponse
	err := c.request(ctx, "GET", path, query, nil, &result)
	if err != nil {
		return nil, err
	}
	return &result, nil
}

// GetFunctionInfoByName Manifest + description
func (c *Client) GetFunctionInfoByName(ctx context.Context, namespace string, name string, version string) (*FunctionInfo, error) {
	path := fmt.Sprintf("/api/v0/func/%s/%s/infos", namespace, name)
	query := url.Values{}
	if version != "" {
		query.Set("version", version)
	}
	var result FunctionInfo
	err := c.request(ctx, "GET", path, query, nil, &result)
	if err != nil {
		return nil, err
	}
	return &result, nil
}

// RunFunctionByName Run by namespace/name (simplified)
func (c *Client) RunFunctionByName(ctx context.Context, namespace string, name string, inputs map[string]interface{}) (*RunResult, error) {
	path := fmt.Sprintf("/api/v0/func/%s/%s/run", namespace, name)
	query := url.Values{}
	body := map[string]interface{}{"inputs": inputs}
	var result RunResult
	err := c.request(ctx, "POST", path, query, body, &result)
	if err != nil {
		return nil, err
	}
	return &result, nil
}

