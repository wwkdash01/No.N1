# Workforce MCP v1 员工管理

草案，适用 workforce-registry 0.7.11。应用维护人与安全评审人待认领。关联[部门权限](department-access.md)和[员工生命周期](employee-lifecycle-api.md)。

## 目标与边界

外部客户端按现有权限获取目录、选择模板和账户，创建员工并独立试运行和发布。沿用[官方 MCP SDK](https://github.com/modelcontextprotocol/python-sdk)和[工具定义](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)。独立安装隔离 SDK 依赖。无需更改 Registry 的数据库、Web 与 HTTP 契约。

受信宿主 → 回环 MCP /mcp → 固定 Registry /api/v1/state 核对 actor → 对应 HTTP 操作。每次调用重读绑定和凭据摘要，下游令牌独立签发。每个下游操作仍由 Registry 校验当时的操作者角色、部门与账户权限。只返回界面所需字段，省略身份原文、请求日志、执行配置、模板正文。调用方不能传入目标 URL、操作者、凭据或扩展参数。

## 接口与恢复

工具名和封闭 JSON Schema 见 [employee.py](../../applications/workforce-mcp/src/non1_mcp/employee.py)。目录直接使用 state 中的可见项，输入列表按员工读取。创建携带模板版本、账户与业务 key。沿用 /employees 的同键重放、内容冲突与绑定检查。试运行沿用独立 key。查询试运行会刷新原有观测。发布携带 expected_version，由上游重验试运行状态与证据。失败后先回查员工与试运行记录，版本冲突须获取最新状态。UPSTREAM_UNCONFIRMED 表示结果未知，禁止自行更换业务键重发。

## 兼容、验收与限制

[安装及回退](../../applications/workforce-mcp/README.md)采用独立进程，停用映射并移除注册即可回退。响应约束为上游 2 MiB、工具 900 KiB。超限时返回错误，不截断。上游全量 state 较大时需另行设计分页端点。服务只支持受信宿主预绑定身份。共享对话部署前需验证真实用户、应用与每轮授权，禁止多用户共用写身份。应用侧的管理员角色只能由受信后端保管。

官方 ClientSession + ASGI 测试覆盖模板冲突、同键重放、试运行失败、成功发布、只读拒绝、跨部门拒绝及凭据异常。使用合成运行时，真实 Worker、用户身份联验和安全评审待完成。
