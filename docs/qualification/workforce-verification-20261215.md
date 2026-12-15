# 工作台 Web 操作复核

2026-12-15，应用版本 0.7.11，复核基线 `bf37c1e`。对照[原浏览器接口清单](workforce-browser-20261215.md)的 82 条记录，另计求助查询和回复两项，共 84 条。OIDC 和本地登录分别登记同一路径的会话读取。每条按 HTTP 方法及路径匹配，应用返回的业务结果另查场景断言。请求成功并不能单独证明业务验收通过。

[逐项核对表](../evidence/workforce-verification-20261215/coverage.json)中，48 条在本版看到成功请求，34 条仅在此前归档的浏览器记录中看到成功请求，另两条边界如下。数字按登记项计数，不代表独立页面数、测试用例数或生产验收数。

- 模板旧版独立分类接口 `PUT /job-templates/{id}/job` 未经页面调用。模板编辑页保存完整模板，曾将已停用岗位改为未分类，并回读版本 3。分类行为有证据，旧路由单独调用不计入页面实测。
- 独立审批决定 `POST /work-items/{id}/approvals/{invocation_id}/decision` 仅有[既有 HTTP 联验](../evidence/human-approval-api-20261205.json)。工作台同步审批事实，独立审批人按执行服务权限决定。本次没有在工作台操作审批决定。

## 浏览器路径与边界

| 入口与操作 | 本版 / 既有 / 其他 | 结果和限制 |
| --- | --- | --- |
| 登录 → 企业设置 → 组织与成员 | 7 / 9 / 0 | [本版合成 OIDC](../evidence/workforce-verification-20261215/oidc.jsonl)登录重定向、回调、重载、活动、退出和退出后再次打开。本地凭据登录另测。[先前浏览器](template-profiles-20261215.md)初始化和修改企业，部门及成员新增、编辑、调整主部门、删除、恢复、再启用。未复验企业 IdP 和长时间续期。 |
| 组织与成员 → 任职、用户组与权限、目录互联 | 0 / 10 / 0 | [组授权与本地 SCIM](template-profiles-20261215.md)覆盖任职、用户组建改、授予只读、绑定账号、来源、重名冲突、重新预览、应用和回看记录。[撤权](access-revocation-20261215.md)含旧响应到达后仍不恢复页面。真实企业目录联验仍待外部条件。 |
| 员工管理 → 岗位、岗位模板 | 0 / 5 / 1 | [岗位与模板](template-profiles-20261215.md)建改、身份筛选、选择执行配置、指纹冲突、历史、岗位停用及分类更新。模板自身没有独立停用验收。 |
| 员工管理 → 数字员工 → 执行记录 | 7 / 9 / 0 | [本版重跑](../evidence/workforce-verification-20261215/work_review_browser.jsonl)含建档、绑定、输入、试运行与发布。[既有生命周期](work-review.md)含编辑、回收和恢复、批量配置、直接派工、历史、停用、重新配置及重新验证。执行器和主体管理均为合成夹具。 |
| 工作与成果 → 工作列表 → 工作详情 | 7 / 1 / 0 | 新建人工确认工作、分派、显式执行、刷新、历轮回查和按轮下载。分派时没有工作运行。[既有失败重试](work-review.md)保留超时、失败、准备下一轮与单独派发的证据。 |
| 工作详情 → 本轮验收、返工 | 2 / 0 / 0 | [本版请求](../evidence/workforce-verification-20261215/work_review_browser.jsonl)与[两轮场景](work-review.md)覆盖退回、过期决定冲突、准备返工、显式再派、通过和旧版成果摘要校验。 |
| 工作详情 → 求助与介入 → 接管与归还 | 5 / 0 / 1 | [本版请求](../evidence/workforce-verification-20261215/work_help_browser.jsonl)读取历史、请求接管、核实旧执行终止、归还、另行派发及同步审批。审批决定边界见上文。 |
| 工作列表 → 待回复 → 求助与介入 | 2 / 0 / 0 | [本版回复与冲突](../evidence/workforce-verification-20261215/replies.json)覆盖当前问题、有效回复和独立进度查询。只读者无写表单。[配套运行时记录](work-help.md)另验回环 HTTP 和同轮恢复。 |
| 工作空间 → 空间详情 → 关联已有内容 | 8 / 0 / 0 | [本版请求](../evidence/workforce-verification-20261215/workspace_browser.jsonl)覆盖创建、改名、归档、恢复、关联、解除、来源核验与下载。工作成果按原工作轮次取回。 |
| 知识库 → 资料详情及工作详情 → 知识库检索出处 | 10 / 0 / 0 | [空间与资料场景](workspace-browser.md)上传、版本、历史下载、编辑与外部来源维护、检索、归档、回收恢复、同步和查看工作出处。对象撤权后下载被拒并清除原文。来源与工具回执均为夹具，未测实际索引、外部页面维护或生产存储。 |

## 额外拒绝与历史回查

- 用合成运行时先显示问题，再将到期时间置为过去，点击发送收到 [QUESTION_NOT_CURRENT](../evidence/workforce-verification-20261215/QUESTION_NOT_CURRENT.png)。恢复夹具的有效时间后，分别在三个独立窗口打开同一问题。第一处发送成功，第二处提交另一答复得到 [QUESTION_REPLY_CONFLICT](../evidence/workforce-verification-20261215/QUESTION_REPLY_CONFLICT.png)。第一处完成接管、核实与归还，第三处用旧轮发送得到 [QUESTION_ROUND_CHANGED](../evidence/workforce-verification-20261215/QUESTION_ROUND_CHANGED.png)。三次拒绝均为 HTTP 409。[页面记录](../evidence/workforce-verification-20261215/stale.jsonl)和[执行端计数](../evidence/workforce-verification-20261215/counts.json)核对一次有效回复、一次取消和两轮共两次运行。
- [事件回查](work-events.md)与[本版页面记录](../evidence/workforce-verification-20261215/work_events.jsonl)核对工作编号、轮次和 Run。管理者可看明确来源的操作人，只读者在事件页看不到操作人，其他部门不能进入。已打开工作后收缩部门范围，再读事件返回 403，详情关闭。没有主动撤权推送。
- [应用切换](work-continuity.md)与[本版页面记录](../evidence/workforce-verification-20261215/work_continuity.jsonl)核对员工、待确认工作、已完成工作及旧成果。真实节点替换、部署排空、旧执行者隔离和生产回滚仍未验证。

## 记录来源与复核方法

归档的 [organization](../evidence/template-profiles-20261215/actions.jsonl) 和 [lifecycle](../evidence/work-review-20261215/lifecycle/actions.jsonl) 分别提供组织与员工历史请求。其余响应来源为本次 Chrome 回环访问，文件名与核对表中的来源名一致。以页面 response 事件记录方法、相对路径和状态码，去掉查询参数、请求体、头部及会话内容。仅统计对应模式的会话路径。HTTP 302 和 303 仅用于登录流程。成功、冲突、拒绝和超时在逐项表中分别保留。未将脚本直接发出的拒绝检查当作页面按钮请求。

复跑时在隔离环境安装应用、Playwright 与 Chrome，前端按锁文件构建。使用新输出目录。额外登录使用 test_oidc_login.OIDCLoginTests 的提供方与回环授权码跳转，问题过期与并发使用 qualify_work_help_browser.py 的隔离夹具并按上面的步骤控制到期时间和窗口。下列命令复跑仓库内五个标准脚本，不自动生成上述临时补充场景。

```sh
(cd frontend && npm ci && npm run build)
for suite in work_review_browser work_help_browser work_continuity workspace_browser work_events
do
  CHROME_CHANNEL=chrome python "scripts/qualify_${suite}.py" --output "workspace/check-${suite}"
done
(cd docs/evidence/workforce-verification-20261215 && shasum -a 256 -c sha256.txt)
```

本次另逐文件复核[九份既有摘要清单](../evidence/workforce-verification-20261215/integrity.json)，共 145 项匹配。所有新场景为隔离工程验证，未执行真实客户数据操作或业务签收。
