# 岗位模板执行配置与组织权限验证

2026-12-15 · No.N+1 0.7.11 · 隔离应用、SQLite、合成组织和身份。覆盖[模板选择与保存](../design/template-profiles.md)及相关组织操作。浏览器使用 Chrome 中文桌面模式，1440 × 1080。所有截图来自隔离实例。

## 执行配置与模板

1. 组织管理员从员工管理新建审核岗，编辑任职要求，在新建岗位模板中选择审核岗并添加工作类型。原页面即使有可用账号，也[只能手填 ID 和指纹](../evidence/template-profiles-20261215/before.png)。
2. 通过 No.N+1 配置两个未分配的独立账号，使用公开 SDK 0.1.23 对接 DiOS 隔离 HTTP 服务。运行时接口代码基于 HQIT/DiOS `d659f17`，合成主体和 Profile 由测试服务预置。受限账号显示[没有合格配置](../evidence/template-profiles-20261215/restricted.png)。切换获准账号，[选择 review](../evidence/template-profiles-20261215/selected.png) 后指纹自动带入，浏览器读取该字段的 readOnly 为 true。创建后[版本 1](../evidence/template-profiles-20261215/history.png)的指纹与所选目录一致。
3. 另用可控制响应的本地 HTTP 替身验证故障。编辑职责，选择替身配置并在保存前更改上游指纹，更新返回 [409](../evidence/template-profiles-20261215/stale.png)。刷新时旧值不会自动更新。模拟上游拒绝，查询返回 [502](../evidence/template-profiles-20261215/denied.png)。恢复使用获准的 DiOS 账号并重新选择，保存为[版本 2](../evidence/template-profiles-20261215/revised.png)，历史仍能选择版本 1。
4. [停用岗位](../evidence/template-profiles-20261215/retired.png)后，新模板不再提供该岗位，旧模板仍保留原分类。通过配置页将适用岗位改为未分类，刷新可见[版本 3](../evidence/template-profiles-20261215/classification.png)。本次使用完整模板更新，未调用旧版单独分类接口。分类编辑使用离线已有引用，不进行在线授权验证。

## 组织、登录与目录

| 场景 | 浏览器观察 |
|---|---|
| 企业初始化与会话 | 空库初始化，后续修改企业名称、退出并换只读账号登录，能看到新名称与[无写操作的列表](../evidence/template-profiles-20261215/readonly.png)。另用作者 OIDCLoginTests 的模拟提供方，实际浏览器经过登录、回调、[页面重载](../evidence/template-profiles-20261215/oidc.png)、活动和[退出](../evidence/template-profiles-20261215/signout.png)，再进入时需登录 |
| 成员与部门 | 建立两个部门，添加成员并[调整主部门](../evidence/template-profiles-20261215/transfer.png)。原任职仍勾选，后续显式去掉。删除和恢复[成员](../evidence/template-profiles-20261215/restored.png)与[已改名的部门](../evidence/template-profiles-20261215/department.png)，均保持停用，随后分别启用 |
| 目录来源与审核 | 作者 DirectoryTests 的本地 SCIM HTTP 服务提供两人两组。与同级销售部重名时[出现冲突](../evidence/template-profiles-20261215/conflict.png)，确认按钮禁用。处理本地重名后重新预览并[确认应用](../evidence/template-profiles-20261215/applied.png)，重新打开[同步历史](../evidence/template-profiles-20261215/plan.png)核对结果 |
| 岗位任职与组授权 | 先设置研发部任职，再建立本地组、添加成员、[配置只读范围](../evidence/template-profiles-20261215/grant.png)和绑定登录账号。另一个会话仅看到研发部，可[查看模板历史](../evidence/template-profiles-20261215/reader-template.png)，无编辑入口。撤权和延迟响应见[单独验证](access-revocation-20261215.md)。最后编辑本地组并移除成员 |

[操作记录](../evidence/template-profiles-20261215/actions.jsonl)和[合成 OIDC 记录](../evidence/template-profiles-20261215/oidc.jsonl)只记录方法、路径和状态码。OIDC 使用开发回环模式与测试签发方。真实企业 SSO、目录、生产策略及 Worker 执行未在此验证。

## 自动验证与复现

安装仓库锁定的依赖和当前应用包，使用独立临时状态目录。执行以下命令。

```sh
python scripts/qualify_workforce_registry.py --output workspace/workforce
python scripts/qualify_directory_bridge.py --output workspace/directory
python -m unittest discover -s scripts/tests -v
(cd frontend && npm test && npm run build)
(cd docs/evidence/template-profiles-20261215 && shasum -a 256 -c sha256.txt)
```

[应用测试](../evidence/template-profiles-20261215/workforce.json)包含目录授权、账号占用、保存时指纹变更、接口不兼容、授权在查询途中失效及格式不完整的响应。[目录桥接](../evidence/template-profiles-20261215/directory.json)、[脚本测试](../evidence/template-profiles-20261215/contracts.txt)、[前端测试](../evidence/template-profiles-20261215/frontend.txt)及[生产构建](../evidence/template-profiles-20261215/build.txt)分别留存。前端复用了同一锁文件已安装的依赖。

要接入获准的真实测试目录，在隔离应用的 accounts 中配置 DiOS 服务根地址和单独的受保护凭据文件，限制测试操作人的 account_ids。准备一名对同一 Profile 有读取和提交权限的独立主体，以及一名缺少提交权限的主体。按上面步骤核对候选和保存结果。故障场景仅在可控制的测试来源中复现。
