# Workforce MCP 资源令牌联验

基线 c9ab20f，变更 f6c7e3b。参见[部署说明](../design/workforce-access.md)和[脱敏结果](../evidence/workforce-introspection/)。旧版 workforce-access 记录只代表当时部署。

## 复跑

Python 3.12，安装根依赖和 applications/workforce-mcp。使用 MCP SDK 1.30.0、ASGI 服务和隔离运行时，模拟内省。注册服务 128 项、MCP 15 项通过。结果保留测试名称、状态和汇总，去除路径、耗时告警和 Authlib 弃用告警。

```sh
python -m unittest discover -s applications/workforce-registry/tests -v
PYTHONPATH=applications/workforce-registry/tests python -m unittest discover -s applications/workforce-mcp/tests -v
(cd docs/evidence/workforce-introspection && shasum -a 256 -c sha256.txt)
```

入口测试覆盖错发行方、过期、未登记客户端、未映射主体、多受众、缺读范围、内省不完整和断线。SDK 工具测试覆盖缺写和派发范围、部门隔离、提交前主体变化、执行许可、页面跟随凭据缺失、错误和清空。未发生降级直办。

## 两用户实测

1. 在隔离 Docker 网络启动 [Panelion 原版](https://github.com/SUGE2016/panelion/tree/1791dd3da5c5b8177069b3849afb6cad75ef1067/hqit-IdP-OIDC) 和 PostgreSQL 16，应用迁移。发行方使用容器回环 HTTP，仅测试开启 allow_loopback_http。创建两个临时账户和两个资源 https://non1.test/mcp、https://dios.test/mcp，分别配置各自 read、write 范围和独立内省客户端。
2. 以测试 Web 客户端登录，校验签名和第二客户端单点登录。动态注册公共客户端，以 S256、state、资源指示和同意页分别取得两资源的不透明令牌。清除测试客户端 Cookie 后，另一用户重新登录并授权 non1.read non1.write。
3. 用注册服务测试夹具建立本地工作环境，分别按 sub 映射 admin、reader。配置 public_url 为 https://non1.test，内省路径 /oauth/introspect。按 test_oauth.py 的连接方式调用真实 ASGI 服务和 SDK，网络内省无桩。依次提交另一资源令牌和 Web 登录访问令牌，均返回 401。
4. 同一 SDK 客户端先用管理员令牌调用 non1_create_work 成功，再换只读用户令牌和新业务键，收到 ADMIN_REQUIRED。non1_list_work 仍只返回一项。panelion.txt 为断言输出。

## 原生 Web 与目录禁用

另建无 email 的临时用户，按 sub 映射管理员，登记回调 https://non1.test/api/v1/auth/callback 和独立目录管理客户端。用 HTTP 客户端携带会话 Cookie 走原生登录、授权和回调，UserInfo 无 email，登录 302、回调 303，会话识别 admin。通过 SCIM GET 读取版本，带 If-Match PUT 设置 active=false。资源内省变为 inactive，下一次 GET /api/v1/auth/session 返回 200、authenticated=false 并清除 Cookie。重新启用后提交旧 Cookie 仍未登录。见 web.txt。

仅验证请求时复核。未验证静止页面主动登出、长连接中止、真实业务执行器、外部网关、反代或跨域浏览器。生产必须使用 HTTPS。
