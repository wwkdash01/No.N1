# 用户授权与工作跟随验证

基线 0a37176，变更 e361abd、709fc50、fc362d2、5636596、ec11805。对应 [部署与权限设计](../design/workforce-access.md)。[证据目录](../evidence/workforce-access/) 只含隔离样本，browser.jsonl 为人工整理的脱敏步骤和断言。没有记录身份密钥、授权码、令牌、会话、回调 URL 或真实人员资料。

## 本地复跑

Python 3.12，Authlib 1.9.11，MCP 1.30.0，HTTPX 0.28.1。安装依赖后在仓库根执行以下命令。测试通过 ASGI 调真实服务和 MCP SDK，模拟内省、浏览器会话和执行器。OIDC 登录测试单独验证签名、续期和错误。注册服务 128 项、MCP 13 项、前端 29 项通过。另验证子路径构建和 ESLint。原始调试耗时与容器路径已从测试输出摘除。

```sh
python -m unittest discover -s applications/workforce-registry/tests -v
PYTHONPATH=applications/workforce-registry/tests python -m unittest discover -s applications/workforce-mcp/tests -v
(cd frontend && npm ci && npm test && npm run build:non1 -- --base=/workforce/ && npx eslint src/Non1App.tsx src/main.tsx src/apps/workforce vite.config.ts)
(cd docs/evidence/workforce-access && shasum -a 256 -c sha256.txt)
```

验证了 OAuth 错发行方、过期、客户端不在名单、未映射、撤权、内省不可用、错角色、错部门、无独立执行许可、显式授予与版本冲突。跟随另验错误票据、重复回执、值被修改、断线、超时、取消及等待期间撤权。失败场景不转直办。重试前按原调用号读取回执。

## 隔离 HTTPS 与 Chrome

1. 独立测试实例，真实 Keycloak 授权码、PKCE、持久数据库、反代、浏览器与两个独立用户上下文。登录管理用户，登记员工，使用隔离样本试运行，成功后发布。试运行产生一次执行，与业务工作的执行计数分开。[登录身份页](../evidence/workforce-access/auth.png) 展示有效权限。只读用户登录成功，未映射用户被拒。
2. 预注册 direct 客户端复用各自浏览器登录，授权和换票均传目标资源。Keycloak 内省将两个受众合并，校验内省 active 和受众后还要核对同一令牌原始单一受众。以另一平台为目标且含本地读取范围返回 401，正确目标缺读取范围返回 403。只读账号即使申请了写范围，建工仍被本地角色拒绝。
3. 管理员直办建工、分派，读取到空运行编号。重启后同键返回原工作及版本。两账号打开同一工作第 1 轮，[管理视图](../evidence/workforce-access/admin.png) 和 [只读视图](../evidence/workforce-access/reader.png) 对照。[同源 iframe](../evidence/workforce-access/embed.png) 实际显示指定轮次。编辑草稿时另一个客户端新建工作，观察页列表收到更新且草稿保留。退出后会话不可用。
4. 隔离联验临时允许 direct 跟随。真实页面先打开再请求[新建](../evidence/workforce-access/follow-create.png)，再先发请求后开[分派页](../evidence/workforce-access/follow-assign.png)。两次页面回执均 200，工作版本为 2，员工正确，未产生业务运行。恢复仅 gateway 可跟随后，direct 携页面头拒绝。与外部宿主和真实网关的端到端结果单列，不能以本例替代。

未在本组做跨站 Cookie 兼容性、真实浏览器长时续期、掉电一致性、真实跨系统账户切换或多实例压力验证。单进程队列的断线测试覆盖服务收到断开通知的情况。观察页每三秒核对可见版本，尚未验证大型组织数据量的开销。

## 另一次跨平台派工的工作侧核对

由外部宿主发起的独立测试工作，在管理员登录下只刷新一次。第一轮从运行中版本 3 进入待人工确认版本 4。核对 [页面](../evidence/workforce-access/pending.png) 的运行编号与派发结果一致，接口返回两个成果，未代替用户验收。这条记录仅验证工作侧状态和轮次，不证明宿主的所有授权路径。
