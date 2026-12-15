# No.N1 Workforce MCP

独立 Python 3.11+ 应用，连接已有 Workforce Registry 的 HTTP 服务。员工创建同时绑定授权账户。试运行和发布分别调用上游，使用最新试运行的验证结果。工具发现以 `tools/list` 为准，结果为 JSON 文本，失败设置 `isError`。上游拒绝时保留状态码和错误代号。

在仓库根目录运行以下命令。测试额外使用现有 Registry 的开发依赖和临时数据库。

```sh
python -m pip install ./applications/workforce-mcp
non1-workforce-mcp --config /run/private/bindings.json --port 13188
# 隔离测试环境
python -m pip install -r requirements.txt
PYTHONPATH=applications/workforce-registry/tests python -m unittest discover -s applications/workforce-mcp/tests -v
```

服务仅绑定回环地址的 `/mcp`，使用 Streamable HTTP。受信调用宿主在 Authorization Bearer 中携带独立随机凭据。禁止浏览器直连。跨主机部署需要受控 TLS 入口，固定内部 Host，禁用请求体、认证头及工具结果日志。测试进程可附加 `--stdio-token-file /run/private/client` 使用 stdio，文件由受信宿主独占。两种模式都要配置服务端映射。

```json
{
  "version": 1,
  "audience": "non1-workforce",
  "upstream_url": "https://registry.example.invalid",
  "bindings": [{
    "enabled": false,
    "expires_at": 0,
    "actor": "operator-a",
    "token_sha256": "<sha256 of incoming bearer>",
    "upstream_token_file": "/run/private/operator-a",
    "upstream_token_sha256": "<sha256 of exact file bytes>"
  }]
}
```

映射文件和密钥文件使用受保护的绝对路径，密钥文件权限 0600。每个受信身份使用独立高熵凭据，每个服务使用不同凭据。原子替换配置使绑定生效、过期或撤销，Unix 秒时间戳到期失效。配置中不得写入明文凭据。已发出的上游写操作无法靠撤销回滚。详见[设计](../../docs/design/workforce-mcp.md)。
