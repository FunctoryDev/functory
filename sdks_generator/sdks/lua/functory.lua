-- Functory SDK - Auto-generated from OpenAPI spec.
-- Requires: LuaSocket, dkjson

local http = require("socket.http")
local ltn12 = require("ltn12")
local json = require("dkjson")

local Functory = {}
Functory.__index = Functory

-- Visibility enum
Functory.Visibility = {
    PRIVATE = "private",
    MONETIZED = "monetized",
    OPEN_SOURCE = "open_source",
    SOURCE_AVAILABLE = "source_available"
}

-- RunStatus enum
Functory.RunStatus = {
    QUEUED = "queued",
    RUNNING = "running",
    COMPLETED = "completed",
    FAILED = "failed",
    CANCELED = "canceled"
}

-- Error class
Functory.Error = {}
Functory.Error.__index = Functory.Error

function Functory.Error.new(message, status_code, detail)
    local self = setmetatable({}, Functory.Error)
    self.message = message
    self.status_code = status_code or 0
    self.detail = detail or ""
    return self
end

function Functory.Error:__tostring()
    return string.format("FunctoryError: %s (code: %d)", self.message, self.status_code)
end

-- Client class
function Functory.new(api_key, base_url)
    local self = setmetatable({}, Functory)
    self.api_key = api_key
    self.base_url = (base_url or "https://api.functory.ai"):gsub("/$", "")
    return self
end

function Functory:request(method, path, query, body)
    local url = self.base_url .. path

    -- Build query string
    if query then
        local parts = {}
        for k, v in pairs(query) do
            if v and v ~= "" then
                table.insert(parts, k .. "=" .. tostring(v))
            end
        end
        if #parts > 0 then
            url = url .. "?" .. table.concat(parts, "&")
        end
    end

    local response_body = {}
    local request_body = body and json.encode(body) or nil

    local _, status_code = http.request{
        url = url,
        method = method,
        headers = {
            ["X-API-Key"] = self.api_key,
            ["Content-Type"] = "application/json",
            ["Content-Length"] = request_body and #request_body or 0
        },
        source = request_body and ltn12.source.string(request_body) or nil,
        sink = ltn12.sink.table(response_body)
    }

    local response_str = table.concat(response_body)
    local data = json.decode(response_str)

    if status_code >= 400 then
        local detail = data and data.detail or ""
        error(Functory.Error.new("API error: " .. status_code, status_code, detail))
    end

    return data
end

-- Get token balance
function Functory:get_tokens_balance()
    local path = "/api/v0/tokens"
    return self:request("GET", path, nil, nil)
end

-- Search functions
function Functory:search_functions(q, namespace, visibility)
    local path = "/api/v0/search"
    local query = {
        ["q"] = q,
        ["namespace"] = namespace,
        ["visibility"] = visibility,
    }
    return self:request("GET", path, query, nil)
end

-- Manifest + description
function Functory:get_function_info_by_name(namespace, name, version)
    local path = "/api/v0/func/" .. namespace .. "/" .. name .. "/infos"
    local query = {
        ["version"] = version,
    }
    return self:request("GET", path, query, nil)
end

-- Run by namespace/name (simplified)
function Functory:run_function_by_name(namespace, name, inputs)
    local path = "/api/v0/func/" .. namespace .. "/" .. name .. "/run"
    return self:request("POST", path, nil, { inputs = inputs })
end

return Functory
