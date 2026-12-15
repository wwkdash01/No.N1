# 工作工具契约验证

2026-12-15，基线 fea20aa 和[员工工具](workforce-mcp.md)。Python 3.12.14、MCP 1.30.0、HTTPX 0.28.1。按[设计](../design/work-mcp.md)核对工作状态、权限与回执。在仓库根按[说明](../../applications/workforce-mcp/README.md)安装后执行

```sh
PYTHONPATH=applications/workforce-registry/tests python -m unittest discover -s applications/workforce-mcp/tests -v
(cd docs/evidence/work-mcp && shasum -a 256 -c sha256.txt)
```

[工具发现](../evidence/work-mcp/tools.json)与[逐次调用记录](../evidence/work-mcp/calls.jsonl)来自官方 MCP Streamable HTTP 客户端和 Registry ASGI 应用。扩展字段已脱敏。每例使用独立临时数据库和 SDK 形状的测试执行器，work_runs 计不同执行键。[工作组两例通过](../evidence/work-mcp/test.txt)，另复跑员工组三例。

- 同键创建重放得到同一工作，更换正文冲突。分派零执行，显式派发重放后一次。假确认、错误操作人、过期、换决定和换备注被拒。独立授权退回后准备返工，旧轮重放未写到新轮。显式再派发产生第二次执行。旧轮错配被拒，第二轮通过后重复请求仍只有两笔人工决定。只读可查看历史成果，摘要错误拒绝，不可创建。其他部门无法查详情。
- 失败后原键重试只准备新轮，同键换目标冲突，显式派发后累计两次执行。

核验范围为原业务状态、受信模拟授权与工具协议。未接前台用户认证、真人确认签发、真实 Worker、外部网络和生产数据。
