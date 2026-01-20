# LLM API 网关监控平台

## 项目概述

本项目构建了一个基于 APISIX + Prometheus + Grafana 的大模型 API 网关监控平台，用于聚合管理多个 LLM 服务商的 API，并提供详细的 Token 使用量监控和可视化分析。

## 核心功能

### 🔗 API 聚合管理
- **统一入口**: 提供 OpenAI 兼容的 API 接口，支持多个 LLM 服务商
- **路由管理**: 智能路由到不同的模型服务商（OpenAI、Claude、文心一言等）
- **负载均衡**: 支持多实例部署，自动故障转移

### 📊 Token 流量监控
- **实时提取**: 自动从 API 响应中提取 Token 使用数据
- **多维统计**: 按服务商、模型、消费者、时间段统计 Token 使用量
- **成本估算**: 基于 Token 使用量计算 API 调用成本

### 📈 可视化分析
- **Grafana 仪表板**: 提供丰富的监控图表和仪表盘
- **趋势分析**: Token 使用趋势、峰值分析、异常检测
- **告警机制**: Token 配额超限、错误率异常等告警规则

### 🔐 安全与权限
- **API 认证**: 支持多种认证方式（API Key、JWT、OAuth）
- **访问控制**: 基于角色的权限管理
- **限流保护**: 防止 API 滥用和恶意攻击

## 技术架构

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   客户端应用    │───▶│   APISIX 网关   │───▶│  LLM 服务商 API │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │
                                ▼
                       ┌─────────────────┐
                       │  Token 提取插件  │
                       └─────────────────┘
                                │
                                ▼
                       ┌─────────────────┐    ┌─────────────────┐
                       │ Prometheus 监控  │───▶│  Grafana 可视化  │
                       └─────────────────┘    └─────────────────┘
```

## 快速开始

### 环境要求
- Docker 20.10+
- Docker Compose 2.0+
- 4GB 以上内存

### 一键部署
```bash
# 克隆项目
git clone <repository-url>
cd llm-api-gateway

# 启动服务
docker-compose up -d

# 验证部署
curl http://localhost:9080/health
```

### 访问服务
- **APISIX 管理界面**: http://localhost:9000
- **Grafana 监控面板**: http://localhost:3000 (admin/admin)
- **Prometheus**: http://localhost:9090
- **API 网关地址**: http://localhost:9080

## 配置说明

### LLM 服务商配置
在 `config/providers.yml` 中配置您的 API 密钥：
```yaml
providers:
  openai:
    api_key: "sk-your-openai-key"
    base_url: "https://api.openai.com"
  claude:
    api_key: "sk-your-claude-key"
    base_url: "https://api.anthropic.com"
  baidu:
    api_key: "your-baidu-api-key"
    secret_key: "your-baidu-secret-key"
```

### 路由配置示例
```yaml
routes:
  - name: "openai-chat"
    path: "/v1/chat/completions"
    upstream: "openai"
    plugins:
      - name: "token-extractor"
      - name: "prometheus"
```

## 监控指标

### 核心指标
- `llm_request_total`: 请求总数
- `llm_request_duration`: 请求耗时
- `llm_tokens_total`: Token 总数
- `llm_prompt_tokens`: Prompt Token 数
- `llm_completion_tokens`: Completion Token 数

### 标签维度
- `provider`: 服务商（openai、claude、baidu）
- `model`: 模型名称（gpt-4、claude-3等）
- `route`: 路由路径
- `consumer`: 消费者标识
- `status`: 响应状态

## 使用场景

### 🔧 API 聚合平台
- 为多个应用提供统一的 LLM API 接入点
- 简化客户端集成，降低维护成本
- 支持灵活的服务商切换和故障转移

### 💰 成本控制
- 实时监控各应用的 Token 使用量
- 设置预算上限和告警机制
- 分析使用模式，优化成本结构

### 📊 运营分析
- 了解用户的使用习惯和偏好
- 评估不同模型的性能和成本效益
- 为产品决策提供数据支持

### 🛡️ 安全防护
- 防止 API 密钥泄露和滥用
- 实施访问频率限制
- 监控异常使用行为

## 扩展功能

### 🚀 高级特性
- **缓存优化**: 智能缓存相似请求，降低 Token 消耗
- **请求重试**: 自动重试失败的请求，提高可用性
- **日志审计**: 完整的请求响应日志，便于问题排查
- **多租户**: 支持多组织、多项目的资源隔离

### 🔧 自定义插件
- 支持自定义 Token 提取逻辑
- 可扩展的指标收集机制
- 灵活的数据处理管道

## 性能指标

- **延迟**: 网关转发延迟 < 50ms
- **吞吐量**: 单实例支持 1000+ RPS
- **可用性**: 99.9% 高可用保证
- **扩展性**: 支持水平扩展至 100+ 实例

## 支持与贡献

如有问题或建议，欢迎提交 Issue 或 Pull Request。

## 许可证

MIT License - 详见 LICENSE 文件