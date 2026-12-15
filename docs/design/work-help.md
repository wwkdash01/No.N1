# 员工求助与人工介入

工作详情沿用[工作和轮次](work-api-14.md)、[人工介入](human-intervention-15.md)和[成果确认](work-review.md)。员工发问时仍负责本轮工作。回复沿原 Run 返回，接管则请求停止原执行。归还准备新轮次，仍由操作者单独派发。客户应用继续负责业务待办和专用表单。执行服务负责员工主体授权、工具审批和实际恢复。

## 工作 API

使用原登录与部门授权，前缀为 `/api/v1`。[请求定义](../../contracts/non1/v1/intervention-api.schema.json)中的 Reply 对应[问题接口](../../applications/workforce-registry/src/dios_workforce/questions.py)。

| 操作 | 约束与结果 |
| --- | --- |
| `GET /questions?status=open&offset=0&limit=50` | 可加 `work_id`。limit 为 1 至 100。open 含待答和回执待核实，answered 仅含已取得回执的记录，all 合并两类。返回 items、total、offset、limit。 |
| `POST /work-items/{id}/questions/{question_id}/reply` | 先查询当前问题。提交 key、round_number、expected_version、answer，拒绝附加字段。使用工作版本，服务内部按已观测的问题版本回复。 |
| `GET /questions?status=answered&work_id={id}` | 回查原 receipt_id 及该轮当前 runtime_state。旧轮和已经停止观测的工作可能没有实时状态。 |
| `POST /work-items/{id}/refresh` | 原有成果读取、摘要校验及完成条件。人工确认另走 confirm。 |

问题项含 work_id、round_number、work_version、question_id、status、can_reply、prompt、expires_at、runtime_state。首次答复用 work_version 作为 expected_version。收到有效回执后返回工作与轮次标识、问题标识、status=answered、receipt_id、递增后的 work_version 和当时的 runtime_state。waiting_input 可能仍在等待工具，queued 仅表示已排队。同一 Run 可以继续提出其他问题，每题使用独立请求键。查询可能推动执行服务重新核实可恢复条件。

### 权限与并发

仅发现应用管理、当前运行中的工作。按工作部门和员工归属筛选，重新检查在职状态与员工身份。按工作锁定的员工修订选择 Profile。执行服务要求 run.read，回复另需 run.reply，工作只读者不能提交。GET 先在本地取得可见范围，释放注册表锁后并发查询，每个应用实例最多四路，网络等待总限时十秒。返回前重新认证并比对范围、版本、轮次、Run 和身份。范围变化时拒绝旧结果。一次扫描覆盖所选范围的活跃工作，分页在筛选后进行。大范围调用建议按 work_id 收窄。超时或上游失败时不以空列表代替未知状态。

回复在原写锁内核验当前轮次、运行、问题、工作版本、有效期和员工授权。首次发送前在 SQLite 表 work_questions 记录问题关联、提示、原键、工作版本及包含操作人和完整请求的摘要。应用不存储答复正文。使用独立推导的上游键。核验返回的 Run、问题、操作者和上游键后，在同一事务保存回执、一次工作版本变更、事件与审计。重发原请求只返回原回执。首发明确拒绝可解除预留，超时或回执不匹配保留原意图。unconfirmed 仅向原有权操作人提供 key 和 expected_version，按原内容取回回执。旧问题、跨轮、换人、改文或换键均不能覆盖原答复。403 表示权限拒绝，409 要求核对状态，503 表示未确认。上游错误可返回 502。

## 工作台与工具

在工作列表点击「待回复」按页核实，或从工作详情进入「求助与介入」。同一页面显示回复、最新运行状态及接管历史。同步审批记录只拉取事实，保留部分结果和同步失败提示。旧执行尚未确认终态时仅允许核实，不允许归还。独立审批人按原执行服务权限作出决定。工作台与[工具定义](../../applications/workforce-mcp/src/non1_mcp/help.py)不增加投票入口。

沿用[工作 MCP](work-mcp.md)本人映射。non1_list_questions 与 non1_reply_question 复用问题 API。non1_get_interventions、non1_takeover_work、non1_reconcile_takeover、non1_handback_work、non1_refresh_approvals 复用既有介入接口。回复须受信宿主核实本人意图后配置独立的 binding.reply，含 actor、expires_at（Unix 秒）及 request_sha256。摘要取完整工具参数 work_id、question_id、round_number、expected_version、key、answer，经 Python `json.dumps(args,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()` 后计算 SHA-256 十六进制值。仅宿主可修改绑定。授权不能由模型、问题内容或工具参数提供。普通工作台与 HTTP 应用通过本人登录和原有服务端权限操作。

## 兼容与回退

求助需要提供 pending_question 与 reply 的公开 SDK 及配套运行时，联测使用 0.1.24 候选。当前固定依赖尚未包含扩展，旧客户端返回 QUESTION_SDK_REQUIRED。接管、审批同步和原工作 API 可继续使用。发布时先对齐服务、权限及 SDK，再开放求助。回退前先核对未确认答复，停用相关工具与页面，保留新增表和原工作事件。不得把未确认的回复作为新工作重发。[复验记录](../qualification/work-help.md)列出测试边界。
