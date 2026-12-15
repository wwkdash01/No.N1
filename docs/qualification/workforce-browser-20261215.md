# No.N1 · 浏览器业务操作验证

2026-12-15 · 隔离环境基线 · [HQIT/No.N1 docs/index-capability-plan-32 @ 41a8499](https://github.com/HQIT/No.N1/tree/41a8499a3d5b939024da085317f1dfed9ba1f481)。本次记录固定版本在隔离环境中的行为。浏览器路径仅部分覆盖，真实执行和企业身份验证仍待完成。

## 工作与成果的验证结果

1. [工作列表](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/WorkPanel.tsx#L57-L79)从页面选择完成条件。用作者 [WorkApiTests 的员工和模拟执行端](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/tests/test_work_api.py#L13-L55)接真实业务 API，合成执行结果为 succeeded，分别走创建、分派、开始执行和更新执行状态。自动完成可[下载成果](../evidence/workforce-browser-20261215/browser/n05-observe-result.png)，实得 21 字节。
2. 人工确认同路径到[待确认](../evidence/workforce-browser-20261215/browser/n05-observe-manual.png)后无通过或退回操作。另一独立场景通过作者测试接口预置退回，实际打开[需返工](../evidence/workforce-browser-20261215/browser/n06-rejected.png)时也无返工目标表单。预置动作不记 Web 通过。后端接口的退回、重派和通过已在独立应用测试中验证。
3. [作者设计](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/docs/design/human-intervention-15.md#L3-L13)明确要求客户应用承担人工交互。当前工作台保留状态与记录，业务决定需在客户应用完成。

## 验证条件和原始记录

- 空库、模拟执行和预置退回分别使用独立状态目录。空库实例使用开发管理凭据和 SQLite，未配置企业目录、执行账户和模型。真实建档试验仅到员工草稿和待分派工作。合成模板指纹只验证输入、持久化和回读。
- 模拟执行端只替代 DiOS，No.N1 页面、授权、API 和本地存储使用作者源码。[只读列表](../evidence/workforce-browser-20261215/browser/n05-reader.png)和[工作详情](../evidence/workforce-browser-20261215/browser/n05-reader-status.png)可看记录，未见创建和提交动作。负责人、审批权限、执行身份与后端拒绝应另验。
- 按仓库锁定的 HQIT/DiOS b1bea98 安装 Python SDK 0.1.23，独立安装 directory-bridge、workforce-registry[web]。使用 scripts/qualify_workforce_registry.py 和 scripts/qualify_directory_bridge.py。独立测试 [89 项](../evidence/workforce-browser-20261215/workforce_registry.json) 和 [21 项](../evidence/workforce-browser-20261215/directory_bridge.json) 通过，未跳过。[npm test](../evidence/workforce-browser-20261215/frontend-tests.txt) 21 项通过。

测试环境为 Python 3.12.14、Node 26.14.0、Chrome 158。前端按锁文件运行 [npm ci](../evidence/workforce-browser-20261215/install.txt)、[npm run build](../evidence/workforce-browser-20261215/build.txt)。另存[手工路径的浏览器请求与页面快照](../evidence/workforce-browser-20261215/browser/actions.jsonl)和[按源码声明的机器记录](../evidence/workforce-browser-20261215/endpoints.json)。100 条请求按方法、路径和状态码记录，25 条页面快照按截图名、相对路由和可见文本记录。已去除测试服务地址。未记录请求头和请求正文。

### 自动验证和证据完整性

复核时按[应用契约工作流](../../.github/workflows/workforce-registry.yml)执行。[脚本测试](../evidence/workforce-browser-20261215/contract-tests.txt) 8 项通过。提供给边界检查的公开运行时 Schema 的 SHA-256 与[锁文件](../../contracts/dios.lock.json)一致，应用定义自包含，DiOS L1 一致。独立应用测试复跑的用例、结果及源文件摘要与存档一致。前端测试与构建记录取自本次浏览器验证环境。

从仓库根目录运行，使用已安装 requirements.txt 的隔离环境。将 DIOS_SCHEMA 指向锁定版本的 contracts/v1/domain.schema.json。最后一条命令核对[文件摘要清单](../evidence/workforce-browser-20261215/sha256.txt)。

```sh
python -m unittest discover -s scripts/tests -v
python scripts/check_contract_boundaries.py --dios-schema "$DIOS_SCHEMA"
python scripts/qualify_workforce_registry.py --output workspace/workforce
python scripts/qualify_directory_bridge.py --output workspace/directory
(cd frontend && npm ci && npm test && npm run build)
(cd docs/evidence/workforce-browser-20261215 && shasum -a 256 -c sha256.txt)
```

### 浏览器复现与判定

1. 取本页固定版本，在隔离环境使用临时状态目录。测试账户、模型地址、输入及工作内容为合成数据。截图中的 W0 为测试数据前缀。不要将可用凭据写入报告。
2. 使用 Chromium 浏览器，语言 zh-CN，桌面视口 1660 × 1140。先从导航进入目标业务，再核对请求、页面结果以及关闭重开后的状态。测试服务预置的对象须单独记录。
3. 请求成功只说明入口已响应。每个用例以业务终态和可见性为准。拒绝场景必须核查未执行和未越权。未操作、依赖缺失以及仅通过后端验证的动作不得签收。
4. 对照下表的操作、证据及未验证范围。页面变化时按相同权限、初始状态和完成条件复测。测试后停止隔离服务。

按 [企业初始化](../design/enterprise-initialization.md) 启动独立应用。空库准备管理员、只读用户，工作执行用例另用 test_work_api.WorkApiTests 预置的员工及其 Runtime，状态为 succeeded。两次选择不同完成条件后，以同一操作顺序创建工作、分派、开始执行、更新状态、核对结果及可用操作。另建一个独立夹具，在后端依次调用 `running("manual")`、`action(row, "refresh")`、`action(row, "confirm", decision="reject", note="补充出处")`，每步保存返回的 row，再从工作列表打开详情核对需返工状态。最后用只读用户复查原模拟执行实例。外部目录及真实执行环境需独立联验。

## 按业务逐项核对

| 业务 | 本轮观察 | 缺口或待验项 |
|---|---|---|
| WN01 登录、企业与成员 | 从空库完成企业初始化、建部门和成员。切换页面后能查到人员和部门。另测只读用户无新建工作按钮。 [实测页面](../evidence/workforce-browser-20261215/browser/n01-member.png) | OIDC、真实企业目录、调动和回收站恢复尚未逐项实测。 |
| WN02 目录与角色 | 新建本地用户组并勾选成员，保存成功。[目录互联](../evidence/workforce-browser-20261215/browser/n02-scim.png)显示尚未配置目录源。 [实测页面](../evidence/workforce-browser-20261215/browser/n02-groups.png) | 无已配置企业目录，未验证外部同步、权限变更与撤权。 |
| WN03 岗位和模板 | 创建岗位、选择岗位建模板、保存并回读版本 v1。 [实测页面](../evidence/workforce-browser-20261215/browser/n03-template.png) | 使用合成的 ID 与 64 位指纹，真实配置交接未验。岗位分类已有模板编辑路径。 |
| WN04 员工配置及生命周期 | 能创建员工草稿并打开配置执行能力。页面能列出岗位模板。 [实测页面](../evidence/workforce-browser-20261215/browser/n04-config.png) | 空环境的独立执行身份列表为空。管理员预置是现有设计，不能据此判为发布缺页。真实试运行、发布、停用和恢复待验。 |
| WN05 工作创建、分派与执行 | 在空库创建工作并重新登录回查。另用作者预置员工与模拟执行端，Web 完成创建、分派、显式派发、刷新、自动验收、下载 21 字节成果。 [实测页面](../evidence/workforce-browser-20261215/browser/n05-observe-result.png) | 真实 DiOS 与 Worker 联跑、失败重试尚未验。人工验收见下一项。 |
| WN06 人工验收与返工 | 管理员从页面选择人工确认，执行后进入待确认。另在独立夹具中由后端预置已退回工作，页面显示需返工。 [实测页面](../evidence/workforce-browser-20261215/browser/n05-observe-manual.png) | 两次均仅提示去客户应用。页面没有通过、退回或提交返工目标。后端返工测试通过。此处为作者有意分层。 |
| WN07 接管、归还、审批观测 | 后端有介入历史、接管、核对终态、归还、刷新工具审批与提交决定。页面可见工作状态。 | 未查到六项介入调用的页面操作。独立审批仍须由 DiOS 校验。需在真实待接管与待审批状态复测。 |
| WN08 员工求助 | 当前介入记录覆盖接管、归还和审批。 | 员工仍负责工作时主动提问、获授权成员回复并恢复，尚缺完整能力。 |
| WN09 工作空间及关联 | 从工作台创建空间，关联已建工作，关闭重开仍能找到关联和解除入口。 [实测页面](../evidence/workforce-browser-20261215/browser/n09-linked.png) | 未验外部资料下载、空间归档及恢复。 |
| WN10 知识与资料 | 知识库列表能打开，添加、引用、归档和回收站入口可见。工作详情会读取知识引用。 [实测页面](../evidence/workforce-browser-20261215/browser/n10-KB.png) | 未接真实授权知识来源，上传、检索、跨版本引用、归档恢复尚未联验。 |

## 按后端声明核对页面

共 82 处声明。包含机器回调、认证变体和同一业务的多步请求，不能换算为页面覆盖率。仅将本次实际观察到的请求附上状态码。同一路径的认证变体分别保留。浏览器仅测试了开发管理凭据登录，auth/session 的 200 不能证明 OIDC 已验证。

“页面已请求”说明浏览器发出了请求。“模拟执行端”按前述测试条件解读。“未见操作”表示已在当前页面和源码检索范围内检查，仍须依授权和场景判断是否需要新增入口。“待实测”包含有接线线索但缺相应数据的动作。等价路径、系统协议与职责不清的项目单列，未自动排除。

### WN01 登录、企业与成员

核对位置包括 [OrganizationPanel](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/OrganizationPanel.tsx)、[WorkforcePage](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/WorkforcePage.tsx)。

| 操作与接口 | 后端实现 | 本轮观察 |
|---|---|---|
| `GET /api/v1/auth/login` | [login](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/oidc.py#L287) | 待实测 |
| `GET /api/v1/auth/callback` | [callback](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/oidc.py#L304) | 系统／协议 |
| `GET /api/v1/auth/session` | [session](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/oidc.py#L344) | OIDC 未验 200 |
| `POST /api/v1/auth/activity` | [activity](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/oidc.py#L358) | 待实测 |
| `POST /api/v1/auth/logout` | [logout](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/oidc.py#L363) | 待实测 |
| `GET /api/v1/state` | [snapshot](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L195) | 页面已请求 200 |
| `PUT /api/v1/organization` | [organization_settings](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L260) | 页面已请求 200 |
| `POST /api/v1/departments` | [department](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L266) | 页面已请求 200 |
| `PUT /api/v1/departments/{id}` | [department_update](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L271) | 待实测 |
| `POST /api/v1/members` | [member](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L276) | 页面已请求 200 |
| `PUT /api/v1/members/{id}` | [member_update](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L282) | 待实测 |
| `DELETE /api/v1/departments/{id}` | [delete_department](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L290) | 待实测 |
| `POST /api/v1/departments/{id}/restore` | [restore_department](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L296) | 待实测 |
| `DELETE /api/v1/members/{id}` | [delete_member](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L302) | 待实测 |
| `POST /api/v1/members/{id}/restore` | [restore_member](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L308) | 待实测 |
| `GET /api/v1/auth/session` | [auth_mode](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L98) | 页面已请求 200 |

### WN02 目录与角色

核对位置包括 [DirectoryPanel](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/DirectoryPanel.tsx)、[AuthorizationPanel](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/AuthorizationPanel.tsx)。

| 操作与接口 | 后端实现 | 本轮观察 |
|---|---|---|
| `GET /api/v1/authorization` | [view](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/authorization_api.py#L32) | 页面已请求 200 |
| `POST /api/v1/authorization/groups` | [group](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/authorization_api.py#L37) | 页面已请求 200 |
| `PUT /api/v1/authorization/groups/{id}` | [group_update](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/authorization_api.py#L42) | 待实测 |
| `PUT /api/v1/authorization/groups/{id}/grants` | [grants](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/authorization_api.py#L47) | 待实测 |
| `PUT /api/v1/authorization/operators/{id}/member` | [binding](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/authorization_api.py#L52) | 待实测 |
| `PUT /api/v1/members/{id}/jobs` | [jobs](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/authorization_api.py#L57) | 待实测 |
| `GET /api/v1/directory/sources` | [directory_sources](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L226) | 页面已请求 200 |
| `POST /api/v1/directory/{source}/preview` | [directory_preview](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L233) | 待实测 |
| `GET /api/v1/directory/plans/{id}` | [directory_plan](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L242) | 待实测 |
| `POST /api/v1/directory/plans/{id}/apply` | [directory_apply](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L248) | 待实测 |

### WN03 岗位和模板

核对位置包括 [JobCatalog](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/JobCatalog.tsx)、[TemplatePanel](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/TemplatePanel.tsx)。

| 操作与接口 | 后端实现 | 本轮观察 |
|---|---|---|
| `POST /api/v1/jobs` | [create](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/jobs.py#L68) | 页面已请求 200 |
| `PUT /api/v1/jobs/{id}` | [update](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/jobs.py#L73) | 待实测 |
| `PUT /api/v1/job-templates/{id}/job` | [classify](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/jobs.py#L78) | 核对等价操作 |
| `GET /api/v1/job-templates/{id}` | [detail](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/templates.py#L74) | 页面已请求 200 |
| `POST /api/v1/job-templates` | [create](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/templates.py#L78) | 页面已请求 200 |
| `PUT /api/v1/job-templates/{id}` | [update](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/templates.py#L84) | 待实测 |

### WN04 员工配置及生命周期

核对位置包括 [EmployeePanel](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/EmployeePanel.tsx)、[EmployeeHistory](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/EmployeeHistory.tsx)。

| 操作与接口 | 后端实现 | 本轮观察 |
|---|---|---|
| `PUT /api/v1/employees/{id}` | [edit](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/employee_lifecycle.py#L35) | 待实测 |
| `DELETE /api/v1/employee-drafts/{id}` | [delete_draft](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/employee_lifecycle.py#L50) | 待实测 |
| `POST /api/v1/employee-drafts/{id}/restore` | [restore_draft](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/employee_lifecycle.py#L62) | 待实测 |
| `DELETE /api/v1/employees/{id}` | [delete](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/employee_lifecycle.py#L72) | 待实测 |
| `POST /api/v1/employees/{id}/restore` | [restore](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/employee_lifecycle.py#L84) | 待实测 |
| `POST /api/v1/employees/{id}/enable` | [enable](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/employee_lifecycle.py#L94) | 待实测 |
| `POST /api/v1/employee-batches` | [batch](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/employee_lifecycle.py#L124) | 待实测 |
| `POST /api/v1/employee-drafts` | [employee_draft](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L314) | 页面已请求 200 |
| `POST /api/v1/employees` | [employee](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L327) | 待实测 |
| `GET /api/v1/employees/{id}` | [employee_detail](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L373) | 待实测 |
| `GET /api/v1/employees/{id}/inputs` | [inputs](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L380) | 待实测 |
| `POST /api/v1/employees/{id}/trial` | [trial](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L387) | 待实测 |
| `GET /api/v1/employees/{id}/runs/{run_id}` | [observed](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L426) | 待实测 |
| `POST /api/v1/employees/{id}/publish` | [publish](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L432) | 待实测 |
| `POST /api/v1/employees/{id}/submit` | [submit](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L446) | 待实测 |
| `POST /api/v1/employees/{id}/disable` | [disable](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/service.py#L459) | 待实测 |

### WN05 工作创建、分派与执行

核对位置包括 [WorkPanel](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/WorkPanel.tsx)、[WorkforcePage](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/WorkforcePage.tsx)。

| 操作与接口 | 后端实现 | 本轮观察 |
|---|---|---|
| `GET /api/v1/work-items` | [listing](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/work_api.py#L137) | 页面已请求 200 |
| `POST /api/v1/work-items` | [create](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/work_api.py#L156) | 页面已请求 200 |
| `GET /api/v1/work-items/{id}` | [detail](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/work_api.py#L172) | 模拟执行端 200 |
| `POST /api/v1/work-items/{id}/assign` | [assign](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/work_api.py#L176) | 模拟执行端 200 |
| `POST /api/v1/work-items/{id}/dispatch` | [dispatch](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/work_api.py#L192) | 模拟执行端 200 |
| `POST /api/v1/work-items/{id}/refresh` | [refresh](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/work_api.py#L200) | 模拟执行端 200 |
| `POST /api/v1/work-items/{id}/retry` | [retry](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/work_api.py#L231) | 待实测 |
| `GET /api/v1/work-items/{id}/rounds/{number}/artifacts/{artifact_id}` | [artifact](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/work_api.py#L238) | 模拟执行端 200 |

### WN06 人工验收与返工

核对位置包括 [WorkPanel](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/WorkPanel.tsx)。

| 操作与接口 | 后端实现 | 本轮观察 |
|---|---|---|
| `POST /api/v1/work-items/{id}/confirm` | [confirm](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/work_api.py#L216) | 未见操作 |
| `POST /api/v1/work-items/{id}/rework` | [rework](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/work_api.py#L224) | 未见操作 |

### WN07 接管、归还、审批观测

核对位置包括 [WorkPanel](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/WorkPanel.tsx)。

| 操作与接口 | 后端实现 | 本轮观察 |
|---|---|---|
| `GET /api/v1/work-items/{id}/interventions` | [history](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/intervention_api.py#L43) | 未见操作 |
| `POST /api/v1/work-items/{id}/takeover` | [takeover](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/intervention_api.py#L49) | 未见操作 |
| `POST /api/v1/work-items/{id}/takeover/reconcile` | [reconcile](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/intervention_api.py#L60) | 未见操作 |
| `POST /api/v1/work-items/{id}/handback` | [handback](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/intervention_api.py#L70) | 未见操作 |
| `POST /api/v1/work-items/{id}/approvals/refresh` | [refresh](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/intervention_api.py#L78) | 未见操作 |
| `POST /api/v1/work-items/{id}/approvals/{invocation_id}/decision` | [decide](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/intervention_api.py#L86) | 未见操作 |

### WN08 员工求助

核对位置包括 [WorkPanel](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/WorkPanel.tsx)。

本版本未找到独立的员工提问与回复接口。

### WN09 工作空间及关联

核对位置包括 [SpacePanel](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/SpacePanel.tsx)、[WorkPanel](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/WorkPanel.tsx)。

| 操作与接口 | 后端实现 | 本轮观察 |
|---|---|---|
| `GET /api/v1/spaces` | [listing](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/spaces.py#L90) | 页面已请求 200 |
| `POST /api/v1/spaces` | [create](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/spaces.py#L102) | 页面已请求 200 |
| `GET /api/v1/spaces/{id}` | [detail](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/spaces.py#L113) | 页面已请求 200 |
| `PUT /api/v1/spaces/{id}` | [update](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/spaces.py#L117) | 待实测 |
| `POST /api/v1/spaces/{id}/links` | [link](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/spaces.py#L127) | 页面已请求 200 |
| `POST /api/v1/spaces/{id}/links/{link_id}/remove` | [remove](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/spaces.py#L142) | 待实测 |
| `GET /api/v1/spaces/{id}/links/{link_id}/object` | [observe](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/spaces.py#L169) | 待实测 |
| `GET /api/v1/spaces/{id}/links/{link_id}/download` | [download](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/spaces.py#L171) | 待实测 |

### WN10 知识与资料

核对位置包括 [KnowledgePanel](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/KnowledgePanel.tsx)、[DocumentVersions](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/DocumentVersions.tsx)、[WorkKnowledge](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/frontend/src/apps/workforce/WorkKnowledge.tsx)。

| 操作与接口 | 后端实现 | 本轮观察 |
|---|---|---|
| `POST /api/v1/knowledge/uploads` | [upload](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/knowledge.py#L95) | 待实测 |
| `GET /api/v1/knowledge` | [listing](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/knowledge.py#L153) | 页面已请求 200 |
| `POST /api/v1/knowledge` | [create](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/knowledge.py#L187) | 待实测 |
| `PUT /api/v1/knowledge/{id}` | [update](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/knowledge.py#L189) | 待实测 |
| `PUT /api/v1/knowledge/{id}/external-source` | [external_source](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/knowledge.py#L192) | 待实测 |
| `GET /api/v1/knowledge/{id}/versions` | [versions](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/knowledge.py#L208) | 待实测 |
| `POST /api/v1/knowledge/{id}/lifecycle` | [lifecycle](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/knowledge.py#L217) | 待实测 |
| `POST /api/v1/knowledge/{id}/search` | [search](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/knowledge.py#L239) | 待实测 |
| `POST /api/v1/work-items/{work_id}/knowledge/refresh` | [refresh](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/knowledge_citations.py#L19) | 待实测 |
| `GET /api/v1/work-items/{work_id}/knowledge` | [history](https://github.com/HQIT/No.N1/blob/41a8499a3d5b939024da085317f1dfed9ba1f481/applications/workforce-registry/src/dios_workforce/knowledge_citations.py#L71) | 页面已请求 200 |
