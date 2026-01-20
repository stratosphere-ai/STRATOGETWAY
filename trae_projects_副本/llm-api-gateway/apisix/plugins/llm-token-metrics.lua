local core = require("apisix.core")
local cjson = require("cjson.safe")
local prometheus_exporter = require("apisix.plugins.prometheus.exporter")

local plugin_name = "llm-token-metrics"

local schema = {
    type = "object",
    properties = {},
}

local _M = {
    version = 0.1,
    priority = 500,
    name = plugin_name,
    schema = schema,
}

local metrics = {}

-- Initialize metrics
local function init_metrics()
    local registry = prometheus_exporter and prometheus_exporter.registry
    
    if not registry and prometheus_exporter and prometheus_exporter.get_prometheus then
        registry = prometheus_exporter.get_prometheus()
    end

    if not registry then
        -- Try to create a fallback registry using the same shared dict
        local status, prometheus = pcall(require, "prometheus")
        if status and prometheus and prometheus.new then
            registry = prometheus.new("apisix_", "prometheus-metrics")
        end
    end

    if not registry then
        core.log.warn("Prometheus exporter not found or registry not available")
        return false
    end
    
    if not metrics.prompt_tokens then
        metrics.prompt_tokens = registry:counter(
            "llm_prompt_tokens", "Number of prompt tokens used",
            {"route_name", "model"}
        )
    end
    
    if not metrics.completion_tokens then
        metrics.completion_tokens = registry:counter(
            "llm_completion_tokens", "Number of completion tokens used",
            {"route_name", "model"}
        )
    end
    
    if not metrics.total_tokens then
        metrics.total_tokens = registry:counter(
            "llm_total_tokens", "Total number of tokens used",
            {"route_name", "model"}
        )
    end
    
    return true
end

function _M.init()
    -- Can't init metrics here usually as shared dicts might not be ready?
    -- Standard practice is to do lazy init or in init_worker.
end

function _M.body_filter(conf, ctx)
    -- Accumulate response body
    local chunk, eof = ngx.arg[1], ngx.arg[2]
    
    if not ctx._resp_body then
        ctx._resp_body = ""
    end
    
    if chunk then
        ctx._resp_body = ctx._resp_body .. chunk
    end
end

function _M.log(conf, ctx)
    if not init_metrics() then
        return
    end

    local body = ctx._resp_body
    if not body or #body == 0 then
        return
    end

    -- Try to decode as JSON
    local data, err = cjson.decode(body)
    if err then
        -- core.log.error("Failed to decode JSON response: ", err)
        -- It might be a stream or non-JSON response, ignore silently
        return
    end

    if not data or not data.usage then
        return
    end

    local usage = data.usage
    local prompt_tokens = usage.prompt_tokens or 0
    local completion_tokens = usage.completion_tokens or 0
    local total_tokens = usage.total_tokens or 0
    local model = data.model or "unknown"

    local route_name = "unknown"
    if ctx.matched_route and ctx.matched_route.value and ctx.matched_route.value.name then
        route_name = ctx.matched_route.value.name
    end

    -- Update metrics
    if metrics.prompt_tokens then
        metrics.prompt_tokens:inc(prompt_tokens, {route_name, model})
        metrics.completion_tokens:inc(completion_tokens, {route_name, model})
        metrics.total_tokens:inc(total_tokens, {route_name, model})
    end
    
    core.log.info("LLM Metrics - Route: ", route_name, ", Model: ", model, 
                  ", Tokens: ", total_tokens, 
                  " (P: ", prompt_tokens, ", C: ", completion_tokens, ")")
end

return _M
