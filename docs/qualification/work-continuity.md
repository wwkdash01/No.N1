# 工作台切换前后连续性验证

2026-12-15，No.N+1 应用基线 `dde003f`，Chrome 桌面中文界面，1440 × 1080。按 [#13 员工身份与历史连续性](https://github.com/HQIT/No.N1/issues/13) 记录应用侧工程结果。运行时为两套合成 SDK 客户端，第二套预置原有运行标识，按运行编号生成不同的固定成果。未执行真实独立节点替换、排空协议、旧执行者写入隔离、部署恢复或回滚。真实跨实现验收与用户验收仍待完成。

## 操作与结果

1. 使用独立 SQLite 和应用 API 派发两项工作。两次运行均达到终态，一项已完成，一项仍需人工确认。确认运行均已结束后停止服务。
2. 保留状态目录，新建应用实例，切换合成执行客户端并轮换操作凭据。启动前使用现有发布校验函数核对不支持受控执行的配置，得到 E2AG_REQUIRED。
3. 切回原执行客户端，再次重建应用实例，保持旧凭据失效。三个阶段分别以新浏览器登录，从「员工管理 → 数字员工」核实员工，再从「工作与成果 → 工作列表」打开两项工作，确认待验收表单只出现在待确认工作。逐项下载并按原轮次校验文件长度和 SHA-256。

| 阶段 | 浏览器记录 | 一致性核对 |
| --- | --- | --- |
| 切换前 | [待确认工作](../evidence/work-continuity-20261215/before.png) | [原始记录](../evidence/work-continuity-20261215/before.json) |
| 切换后 | [待确认工作](../evidence/work-continuity-20261215/replacement.png) | [切换后记录](../evidence/work-continuity-20261215/replacement.json) |
| 切回后 | [待确认工作](../evidence/work-continuity-20261215/return.png) | [切回后记录](../evidence/work-continuity-20261215/return.json) |

三个记录逐字段相等，覆盖员工 ID、启用修订、员工版本、工作 ID、状态、工作版本、轮次、Run 及事件、轮次、成果摘要。两项成果摘要不同。初始派发两次，三个回查阶段均未再提交。另用[同一服务的 HTTP 写请求](../evidence/work-continuity-20261215/checks.json)核实只读与跨部门 403、轮换后的旧操作凭据 401、员工主体不匹配 409。旧执行者在独立运行时的拒写需配套执行层证据。

## 复跑与限制

安装当前仓库依赖、Playwright 和浏览器。可设置 CHROME_CHANNEL=chrome，使用单独安装的 Playwright 时以 PLAYWRIGHT_MODULE 指定模块。使用新目录保存结果。

```sh
(cd frontend && npm ci && npm run build)
python scripts/qualify_work_continuity.py --output workspace/continuity
(cd docs/evidence/work-continuity-20261215 && shasum -a 256 -c sha256.txt)
```

[应用测试入口](../../scripts/qualify_work_continuity.py)和[浏览器断言](../../frontend/tests/work-continuity.browser.mjs)仅适用于隔离夹具。真实切换还需可替换节点、实际运行时的排空与回滚条件，核对旧执行者无法继续提交、恢复过程没有重复派发并保存部署记录。不能据此关闭 #13。
