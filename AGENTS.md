# Service Manager 开发约定

- 此仓是服务管理器的唯一源码维护仓。由最新的 `main` 派生分支。保留 `migration/service-manager` 导入点。原仓各工作树中的同名目录只供旧构建、回读与追溯。
- `src/ghrah_service_manager/` 维护 Init、启动预检、服务编排与回收、控制接口、开机覆盖、项目 Agent 运行意图和服务契约。Kernel 维护进程监督与 SDK，项目应用解释业务配置，发行仓选择组合，工具链管理安装代和更新事务。
- 保留 [启动声明](tests/fixtures/launch-defaults-v1.toml)与[兼容样本](tests/fixtures/launch-cases-v1.json)。新输入先核对授权、归属与错误样本，交由应用复验。旧适配器 `src/ghrah_service_manager_legacy/` 只保留给历史组合对照，不进入独立 wheel。
- 规则以[服务声明](docs/service-manifest.md)和 `package_runtime.py` 为准。从本仓导出，在下游分别复核和接收。不要手改下游生成件。服务策略与运行意图数据库位于实例数据根，禁止打入程序包。
- 用 uv、Python 3.15 和 mei。公开函数提供类型标注与中文说明，生产文件至多 600 行，测试文件至多 800 行。文档和提交描述使用中文，提交遵循 Conventional Commits。
- 提交前执行 `ruff check .` 和 `ruff format --check .`。按[离线交付说明](docs/delivery.md)试构建并核对两仓规则。已发布修订禁止替换字节。调整程序、依赖或 [wheel 说明](docs/runtime.md)导致制品变化时提高相应修订号。新增独立测试要加入交付脚本的安装态测试列表。
- 触及原生入口时用真实的隔离安装代复核 Python 与原生服务图。给 Kernel 测试工程提供锁定的管理器及 `tests/fixture_manifest.py`，禁止隐式读取相邻工作树。全栈测试使用已安装的组合，保留旧代、用户配置和运行数据。

## 版权与 SPDX

- 按 [README](README.md#许可与署名) 保留原署名。新增源码优先在文件头写明真实的 `SPDX-FileCopyrightText` 和 `SPDX-License-Identifier`。不能写注释时用相邻的 `.license` 文件或 [REUSE.toml](REUSE.toml) 中的明确路径。不要从 Git 作者名推定版权归属。
- 引入或更新外部材料时核对出处、版本、许可、版权和适用的 NOTICE。保留上游声明，避免套用项目默认署名。同步核对包清单及 [LICENSE](LICENSE) 与 [标准许可副本](LICENSES/Apache-2.0.txt)，在仓库根运行 `reuse lint`。
