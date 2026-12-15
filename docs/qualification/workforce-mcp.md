# 员工 MCP 端到端契约验证

2026-12-15，No.N1 基线 fea20aa，Python 3.12.14，MCP 1.30.0，HTTPX 0.28.1。对应[员工工具设计](../design/workforce-mcp.md)与[证据目录](../evidence/workforce-mcp/)。在独立解释器按[安装说明](../../applications/workforce-mcp/README.md)准备依赖，在仓库根执行

```sh
PYTHONPATH=applications/workforce-registry/tests python -m unittest discover -s applications/workforce-mcp/tests -p test_employee.py -v
(cd docs/evidence/workforce-mcp && shasum -a 256 -c sha256.txt)
```

官方 ClientSession 经 Streamable HTTP 调用 MCP ASGI 应用，再进入真实 Registry ASGI 路由。使用临时 SQLite 和两个合成执行身份。记录[发现结果](../evidence/workforce-mcp/tools.json)、[执行日志](../evidence/workforce-mcp/test.txt)和[工具实参与回执](../evidence/workforce-mcp/calls.jsonl)。每条计数为当例运行时收到的不同执行键数量，三组用例独立初始化。凭据和恶意扩展字段值已移除。

1. 模板摘要不符时创建被拒，使用目录返回的版本重试。相同业务键两次返回相同员工，目录从一名增至两名。同键改名被拒。
2. 未试运行及最近试运行失败均无法发布。同键重放仅一条试运行。换键提交第二次试运行，成功后按原员工版本发布，重新读取为 active。
3. 只读创建和跨部门查看分别被拒。伪造操作者、令牌、地址及确认字段在调用前被拒。绑定身份漂移、停用、过期、下游凭据摘要不匹配和上下游共用令牌均失败关闭。

未连接真实执行节点、企业目录与前台。该结果不覆盖网络代理、跨主机 TLS、逐轮用户授权和生产密钥轮换。
