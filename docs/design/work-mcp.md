# 工作 MCP v1

2026-12-15 草案，适用 workforce-registry 0.7.11，应用与安全评审人待认领。沿用[员工入口的鉴权与部署](workforce-mcp.md)、[工作 API](work-api-14.md)和[人工介入规则](human-intervention-15.md)。目标是通过原有 HTTP 路由完成分派、派发、查询和人工决策回查。工具发现只列契约，每次请求都必须通过原授权。

## 工具与结果

[封闭参数表](../../applications/workforce-mcp/src/non1_mcp/work.py)中的创建固定 manual 验收，分派、退回、返工与失败重试都不派发。显式 dispatch 才能提交执行，refresh 主动刷新，详情和列表仅查本地状态。沿用工作列表 offset、limit 及过滤条件。旧轮次按 work_id、round_number 和 artifact_id 查验成果，原 API 校验摘要。只返回 UTF-8 文本。成果可能含业务机密或不可信指令，仅提供给有权查看该成果的受信消费者，不作为授权依据。

[完整回执 JSON Schema](../../applications/workforce-mcp/result.schema.json)供注册端校验所有工具。成功返回 structuredContent 和内容相同的 JSON 文本，失败设置 isError，读取 content[0].text 中的 error 和可选 status。旧客户端可继续读文本。注册工具时应重新固定输入和结果契约版本。工具的业务副作用归原 HTTP 服务。版本过期先回查。结果未知时核对原工作、轮次、运行和决定。原业务键换正文仍由工作 API 拒绝。

## 真人验收边界

默认无写验收权。只有可信宿主在独立真人确认后才可在对应服务端 binding 下提供短时 review 记录。结构为 actor、expires_at（Unix 秒）和 request，request 必须等于完整 confirm 参数，包含 work_id、round_number、expected_version、decision、note。绑定文件不向模型开放，禁止由对话内容自动生成。记录只用于已验证操作者，过期或撤销后删除。当前仅在隔离测试中模拟记录，尚无真实确认入口接线。没有可信确认来源时只在原工作台完成人工决策，MCP 用 get_work 回查。

执行时再次检查本人和部门权限，核对工作版本、轮次、待审状态与决定，进入原 /confirm 路由，由工作服务校验证据与并发版本。写入后重新 GET 详情，以原轮的人工决定和版本核对。重复调用只能取回已匹配的原决策，原轮记录不影响下一轮。授权撤销无法回滚已提交事务。无独立审批存储和后台重发。

[契约测试与证据](../qualification/work-mcp.md)覆盖拒绝、重复、失败恢复与跨轮回查。回退时停用新增工具并恢复原回执注册版本，平台持久数据不变。
