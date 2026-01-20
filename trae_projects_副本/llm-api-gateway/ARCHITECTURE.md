# LLM API 网关监控架构设计

## 1. 架构设计

```mermaid
graph TD
    A[客户端应用] --> B[APISIX 网关]
    B --> C[LLM 服务]
    C --> D[JSON 响应]
    D --> B
    B --> E[Prometheus 指标暴露]
    E --> F[Prometheus 采集]
    F --> G[Grafana 可视化]
    
    subgraph "API 网关层"
        B[APISIX + 自定义插件]
    end
    
    subgraph "监控层"
        E[Token 指标]
        F[Prometheus]
        G[Grafana]
    end
    
    subgraph "后端服务"
        C[OpenAI/Claude/文心一言等]
    end
```

## 2. 技术描述

- **网关**: APISIX 3.x + 自定义 Token 提取插件
- **监控**: Prometheus + Grafana
- **部署**: Docker Compose
- **后端**: Node.js 服务（用于指标聚合和自定义处理）

## 3. 核心组件设计

### 3.1 APISIX 自定义插件架构

```mermaid
graph TD
    A[HTTP 请求] --> B[APISIX 路由匹配]
    B --> C[认证插件]
    C --> D[Token 提取插件]
    D --> E[上游代理]
    E --> F[LLM API 响应]
    F --> D
    D --> G[Prometheus 指标推送]
    G --> H[指标暴露端点]
```

### 3.2 Token 提取流程

1. **请求阶段**: 记录请求元数据（用户、路由、时间戳）
2. **响应阶段**: 解析 JSON 响应，提取 usage 字段
3. **指标计算**: 计算 total_tokens、prompt_tokens、completion_tokens
4. **指标推送**: 推送到 Prometheus Pushgateway 或直接暴露

## 4. API 定义

### 4.1 网关路由配置

| 路由 | 用途 | 上游服务 |
|------|------|----------|
| /v1/chat/completions | OpenAI 兼容聊天接口 | 各 LLM 服务商 |
| /v1/completions | 文本补全接口 | 各 LLM 服务商 |
| /metrics | Prometheus 指标暴露 | 内部服务 |
| /admin/* | 管理后台 | 管理界面 |

### 4.2 指标定义

```typescript
interface TokenMetrics {
  // 基础指标
  llm_request_total: Counter  // 请求总数
  llm_request_duration: Histogram  // 请求耗时
  
  // Token 相关指标
  llm_tokens_total: Counter  // Token 总数
  llm_prompt_tokens: Counter  // Prompt Token 数
  llm_completion_tokens: Counter  // Completion Token 数
  
  // 标签
  labels: {
    provider: string      // 服务商 (openai, claude, etc.)
    model: string        // 模型名称
    route: string        // 路由路径
    consumer: string     // 消费者标识
    status: string       // 响应状态
  }
}
```

## 5. 服务器架构

```mermaid
graph TD
    A[APISIX 插件] --> B[Token 提取服务]
    B --> C[指标聚合服务]
    C --> D[Prometheus Pushgateway]
    D --> E[Prometheus Server]
    E --> F[Grafana]
    
    subgraph "网关进程"
        A
    end
    
    subgraph "指标处理层"
        B[Token Extractor]
        C[Metrics Aggregator]
    end
    
    subgraph "监控系统"
        D[Pushgateway]
        E[Prometheus]
        F[Grafana]
    end
```

## 6. 数据模型

### 6.1 监控数据流

```mermaid
sequenceDiagram
    participant Client
    participant APISIX
    participant LLM
    participant MetricsService
    participant Prometheus
    participant Grafana
    
    Client->>APISIX: 发送请求
    APISIX->>MetricsService: 记录请求元数据
    APISIX->>LLM: 转发请求
    LLM-->>APISIX: 返回响应 (含 usage)
    APISIX->>MetricsService: 提取 Token 数据
    MetricsService->>Prometheus: 推送指标
    Prometheus-->>Grafana: 查询数据
    Grafana-->>Client: 展示图表
```

### 6.2 关键配置

```yaml
# docker-compose.yml 核心配置
services:
  apisix:
    image: apache/apisix:3.8.0
    volumes:
      - ./apisix/conf:/usr/local/apisix/conf
      - ./apisix/plugins:/usr/local/apisix/apisix/plugins
    environment:
      - APISIX_STAND_ALONE=true
      
  token-extractor:
    build: ./token-extractor
    ports:
      - "8080:8080"
    environment:
      - PROMETHEUS_PUSHGATEWAY=http://pushgateway:9091
      
  pushgateway:
    image: prom/pushgateway:latest
    ports:
      - "9091:9091"
      
  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus/prometheus.yml:/etc/prometheus/prometheus.yml
    ports:
      - "9090:9090"
      
  grafana:
    image: grafana/grafana:latest
    volumes:
      - ./grafana/dashboards:/etc/grafana/provisioning/dashboards
      - ./grafana/datasources:/etc/grafana/provisioning/datasources
    ports:
      - "3000:3000"
```

## 7. 插件实现要点

### 7.1 Token 提取逻辑

```lua
-- APISIX 插件核心逻辑
local function extract_tokens(response_body)
    local data = json.decode(response_body)
    if data and data.usage then
        return {
            total_tokens = data.usage.total_tokens or 0,
            prompt_tokens = data.usage.prompt_tokens or 0,
            completion_tokens = data.usage.completion_tokens or 0
        }
    end
    return nil
end
```

### 7.2 指标推送

```javascript
// Node.js 指标服务
const client = require('prom-client');
const register = new client.Registry();

// 定义指标
const tokenCounter = new client.Counter({
  name: 'llm_tokens_total',
  help: 'Total LLM tokens consumed',
  labelNames: ['provider', 'model', 'route', 'consumer']
});

// 推送指标
function pushMetrics(tokens, labels) {
  tokenCounter.inc(labels, tokens.total_tokens);
  gateway.pushAdd({ jobName: 'llm-gateway' }, register);
}
```

## 8. 部署和运维

### 8.1 监控面板

- **总览面板**: 整体 Token 使用量、请求量、错误率
- **详情面板**: 按服务商、模型、消费者维度的详细分析
- **趋势面板**: Token 使用趋势、成本估算
- **告警规则**: Token 配额超限、错误率异常

### 8.2 扩展性考虑

1. **水平扩展**: APISIX 集群部署，共享配置中心
2. **性能优化**: 异步指标推送，批量处理
3. **数据持久化**: 历史数据存储，支持长期分析
4. **多租户**: 支持多组织、多项目的隔离