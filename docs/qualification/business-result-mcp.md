# 直接办理与工作委派的业务结果验证

2026-12-15，No.N+1 0.7.11。[测试入口](../../applications/workforce-mcp/tests/test_business_result.py)沿用[工作 MCP](../design/work-mcp.md)绑定和真实应用 HTTP 路由。官方 ClientSession 访问 ASGI 上的 No.N+1 MCP，另一组官方客户端通过内存传输调用合成文档 MCP。测试夹具明确指定直接调用人、员工和只读权限。执行器调用合成工具并返回成果，测试不连接实际业务服务。

| 检查点 | 工作总数 | 合成运行总数 | 文档总数 |
| --- | --- | --- | --- |
| 初始化 | 0 | 0 | 0 |
| 直接办理并重复原请求 | 0 | 0 | 1 |
| 建单、重复建单和分派 | 1 | 0 | 1 |
| 只读和跨部门拒绝后 | 1 | 0 | 1 |
| 显式派发、重放派发、刷新 | 1 | 1 | 2 |
| 新会话查工作与成果 | 1 | 1 | 2 |

直接路径使用 direct，委派路径使用 assigned。每个键重放相同内容只保留一份文档，直接路径同键改文被拒绝。只读用户创建和派发均返回 403，跨部门读取、派发及获取成果均返回 403。授权操作人派发后，刷新校验到待人工确认。重连后按原工作、第一轮和 result 读取员工执行回执，核对文档与执行身份。应用只出现一次派发事件，操作者为绑定的管理员。

[工具入参、回执选项和计数](../evidence/business-result-20261215/trace.json)仅记录测试合成数据，按 session_actor 切换应用操作者。[MCP 8 项回归](../evidence/business-result-20261215/tests.txt)通过，新增测试 Ruff 检查通过。安装[独立测试依赖](../../applications/workforce-mcp/README.md)，指定一个尚不存在的跟踪文件即可复跑。

```sh
PYTHONPATH=applications/workforce-registry/tests NON1_BUSINESS_TEST_OUTPUT=business-result.json python -m unittest discover -s applications/workforce-mcp/tests -v
(cd docs/evidence/business-result-20261215 && shasum -a 256 -c sha256.txt)
```

本组证据验证了既定工具调用顺序下的应用计数、权限、原键幂等和成果回读。工具选择顺序与员工到业务服务的受托身份由夹具给定。未验证对话自动路由、真实身份传递、真实运行时、外部服务持久化或跨系统重启后的幂等。需按实际联验结果另行评估。
