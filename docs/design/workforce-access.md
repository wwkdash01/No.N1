# 工作页面与用户授权

本实现扩展 [OIDC 登录](oidc-login.md)、[部门权限](department-access.md) 和 [工作工具](work-mcp.md)。适用 [#11](https://github.com/HQIT/No.N1/issues/11) 的联验部分。受保护资源和页面跟随属于新增试点。

## 部署

安装根 requirements.txt 和 applications/workforce-mcp。使用 non1-server 的单进程入口，按现有私有配置保留 state_dir、accounts、templates、organization，增加以下字段。所有密钥独立生成，仅挂载服务所有者可读的文件。

```json
{
  "oidc": {
    "issuer": "https://id.example.org",
    "public_url": "https://work.example.org",
    "base_path": "/workforce",
    "client_id": "work-web",
    "client_secret_file": "/secrets/web"
  },
  "operators": [
    {"id":"manager","role":"admin","oidc_subject":"verified-subject-A","allow_dispatch":false},
    {"id":"reader","role":"reader","oidc_subject":"verified-subject-B"}
  ],
  "workforce_oauth": {
    "endpoint":"https://id.example.org/oauth/introspect",
    "client_id":"non1",
    "clients":["registered-client-id"],
    "client_secret_file":"/secrets/resource"
  }
}
```

- 前端在 frontend 中执行 `npm ci && npm run build:non1 -- --base=/workforce/`。同源反代 /workforce/api/ 和 /workforce/mcp，剥离 /workforce 且保留 Host。原路径代理 /.well-known/oauth-protected-resource/workforce/mcp。/workforce/work 和 /workforce/authorization 回退到 SPA。禁用回调和跟随 URL 的访问日志。/api/v1/work-events 禁用代理缓冲，禁用缓存。
- 仅允许登记的嵌入来源。工作 HTML 返回 `Content-Security-Policy: frame-ancestors https://host.example.org`，仅该路径取消 DENY。返回 `Referrer-Policy: no-referrer`。限制反代的导航范围，直接访问其他业务 URL 仍需本地授权。顶层 /workforce/api/v1/auth/login?next=/work 登录后再加载嵌入页。Web 客户端回调 https://work.example.org/workforce/api/v1/auth/callback。根部署省略 base_path 及所有 /workforce 前缀。
- Web 保留原生 OIDC 授权码登录。MCP 只接受资源访问令牌。两者共用配置的发行方和主体映射。切换发行方时重新核对每位成员的 sub，停用旧会话，不按用户名或邮箱自动关联。
- 在授权端登记资源 https://work.example.org/workforce/mcp、下列工具范围及允许内省它的机密客户端 non1。授权和换票都传该 resource。公共客户端使用授权码、S256 和用户同意，把注册返回的客户端 ID 填入 clients。不可将公共客户端 ID 当作网关身份证明。
- 升级时显式填写受信 HTTPS endpoint 和资源 client_id，独立挂载资源 secret。服务以 HTTP Basic 发送资源凭据，表单传 token。响应必须有 active，活跃时须含匹配的 iss、单一 aud（字符串或单元素数组）、sub、client_id、exp 和空格分隔的 scope。令牌本身不解码。授权端返回 inactive 时拒绝，失联或缺少必要字段时暂停调用。禁止记录令牌、Cookie、回调参数和密钥。复测见[资源令牌联验](../qualification/workforce-introspection.md)。

## 权限

已有 /authorization 页负责显式关联成员、分配组与部门权限、查看范围、解绑及查历史。新增加独立执行许可，由另一位组织管理员授予或撤销。OIDC 模式默认不允许派发。部署初始值 allow_dispatch 由首次 Web 变更覆盖。纯静态凭据历史部署保持原行为。每次写仍校验当前成员、角色、部门、员工与工作关系。仅数字员工调用执行服务。该许可不修改执行服务自身授权。

公开 /mcp 不使用原独立受信适配器的共享凭据。工作列表、详情和成果需 non1.read，新建和分派另需 non1.write，派发另需 non1.dispatch 和本地执行许可。其他工具未加入本试点。每次调用在进程内部重新内省，通过受信 ASGI scope 传递已验证主体，复用领域服务。浏览器、模型和请求头均不能设置该 scope。IdP 不可用返回 503，令牌无效 401，未绑定和缺基础范围 403。工具层拒绝用 isError 返回。

## 页面

工作深链 /work?work_id=...&round=1，轮次必须属于可见工作。观察页通过业务 SSE 拉取当前用户可见的版本变化，刷新列表，保护未提交的草稿。跟随限定新建和分派，独立客户端默认直办。可信宿主为单次业务意图产生独立随机值，16 至 96 个 URL 安全字母数字、下划线或短横线。页面 /work?follow=... 和调用头 X-Workbench-Page-Call 使用相同值。值是关联号，用户身份来自各自独立鉴权。默认关闭跟随。启用时在 workforce_oauth 增加 follow_clients（clients 的子集）与 follow_secret_file，单独生成至少 32 字节随机值并用 URL 安全字符保存。仅网关后端通过 TLS 在 X-Workbench-Gateway-Secret 中传该值，禁止下发浏览器或模型。代理不得对公共请求自动注入，日志屏蔽此头。密钥轮换期间未通过验证的跟随请求直接拒绝。网关凭据不改变用户的角色和授权。

首个匹配会话与连接收到唯一票据。页面用真实控件展示并回报最终值，服务在 12 秒内校验、复查权限及版本，再通过原有接口写入。重复调用号不能再次发起写入。页面断开、撤权或值不一致不改为直办。通过 GET /api/v1/work-events/{page} 查询个人回执。unconfirmed 也包括服务在领域提交与回执落盘之间退出，必须人工核对工作和版本，禁止盲重发。重复直办建工仍由原领域 key 去重，分派依靠 expected_version。等待队列仅驻留单进程，不支持跨副本接单。恢复时保留 state_dir。

撤回前先关闭入口和新请求，完成在途回执核对，备份状态，再移除 workforce_oauth 和额外代理。保留 OIDC 配置与本地许可检查。撤回 OIDC 需另行复核旧凭据授权。
