# Service Manager 独立交付和启动输入 v1

管理器由自己的 [mei 配方](../ghrah/recipe.toml)构建。独立交付脚本使用 Linux x86_64，系统包 0.1.0-alpha.0 修订 15 要求 Kernel 0.1.0-alpha.0 修订至少为 4。独立构建固定修订 5 的 SDK，接受该批次的联合回执或仅 Python 回执。运行依赖仍允许修订 4，以便旧实例兼容回读。两者的 Python wheel 均为 0.1.0a0，使用 CPython 3.15.2。配对依据是系统包修订和回执内的文件摘要，仅凭 wheel 文件名无法区分旧组合。

修订 15 在服务进程首次登记方案时，对内核返回的 `RPC_TIMEOUT` 最多重发一次。重发沿用原域、方案、注册键和启动期限，并先确认本次启动仍有效。其他错误、取消、后续业务操作均不重试。启动最终失败时保留服务名和远端错误码。

## 离线构建

在只检出本工程的干净 Git 目录执行下列命令。`KERNEL` 指向含回执、wheel 和系统包的 Kernel 交付目录。`WHEELS` 指向本地 Python 依赖目录。将 uv、python3.15、mei、MXC 1.3.0 的 `lxc-exec` 和 Bubblewrap 加入 PATH。预先准备 `uv-build-constraints.txt` 与 `tools/test-linux-x86_64.txt` 所列的离线依赖和构建缓存。

```sh
uv run --no-project --offline --python 3.15.2 python -I -B tools/deliver.py \
  --kernel "$KERNEL" --wheelhouse "$WHEELS" --out "$OUTPUT"
```

输出使用新目录。脚本接受已锁定的 Kernel 仅 Python 回执或联合回执，核对两份制品，构建系统包，在空环境安装两个 wheel 并执行服务预检、启动输入和逐文件验证。全部通过后才公布 `receipt.json`、mei 的 `build.json`、系统包、wheel、`inputs/` 和 `rules/`。未提交试构建须加 `--development`。

交付后在输出目录执行 `sha256sum -c SHA256SUMS`。回执的 `packages` 记录归档摘要、大小、版本和直接依赖，`files` 还记录启动样本、离线规则与 wheel。构建前后检查提交，打包时核对离线模式、来源与归档，禁止用不同内容覆盖已登记的修订。

交付脚本的 `STANDALONE` 列表指定可在只有管理器和 Kernel 的安装环境中运行的测试和夹具。跨组件测试另需对应的发行组合或源码夹具。在 Linux 的 Subject Project 三服务安装代中，以 `GHRAH_SUBJECT_PROJECT_PLAN` 指向该代的 `runtime-plan.json`，用代内解释器和隔离的 pytest 依赖运行 `tests/test_subject_project_release.py`。无该输入时跳过的测试不能记为联验通过。原生入口另见[原生内核与服务图](runtime.md#验证原生内核与服务图)。

提供 `--mei "$MEI" --toolchain "$TOOLCHAIN"` 可同时只读核对两个下游仓。单独复核可以在已安装管理器 wheel 的环境运行下列命令。

```sh
python -I tools/export_service_contract.py --mei "$MEI" --toolchain "$TOOLCHAIN" --out "$RULES"
```

`manifest.json` 记录服务契约版本、规范化换行后的联合摘要、每个文件的摘要和下游差异。运行代校验规则单独计入文件表。下游差异为 null 表示未比较，为空对象表示已比较且一致。若有差异，独立导出命令保留清单并返回非零状态。共享的 TOML 基础类型只比对，禁止用导出覆盖。

## 配置归属与声明

[服务声明规范](service-manifest.md)的 `config.defaults_artifact` 可引用同包的 `toml-defaults` 制品。仅允许 `ghrah-subject` 的 `subject` 服务定义通过该制品申请环境键，见[完整声明样本](../tests/fixtures/launch-defaults-v1.toml)。以下声明只申请日志级别。

```toml
[launch_inputs]
schema = 1
environment = ["GHRAH_SUBJECT_LOG_LEVEL"]
```

装配器先核验定义、制品归属、路径及内容，再取出声明。在服务配置校验之前移除该声明。发行版设置和投影都不能写入 `launch_inputs`。未知版本、重复或越权的键、多个接收方、接收方与开机或项目管理策略不符均拒绝。旧键没有申请时只记录键名。

接收方在进程环境中取得已授权且实际提供的原始字符串。在服务配置的 `launch_inputs` 中取得以下元数据。

| 字段 | 含义 |
| --- | --- |
| `schema` | 整数 1 |
| `environment` | 按声明顺序列出实际收到的键名，值只通过进程环境传递 |
| `base_dir` | Init 装配时的绝对工作目录，旧相对路径以此为基准 |
| `manifest` | 当前运行描述的绝对路径 |
| `init_protected` | 应由应用纳入保护范围的 Init 路径列表 |
| `intent_dir` | 仅项目工作进程策略启用时提供。由 Init 解析并核对旧意图库位置 |

实例路径投影仍以选定的实例根或数据根为基准。启用项目工作进程策略时须显式提供管理服务的 `data_dir` 供旧意图库检查。正式运行描述的意图目录默认取数据根下的 `init`。应用负责解释用户目录、数据库与项目根、日志级别、路径冲突和旧数据，按[兼容样本](../tests/fixtures/launch-cases-v1.json)验证。样本的 `expected` 路径相对于 `base_dir`，`error` 是应用必须拒绝的情形。其他服务所需的共享路径应通过各自授权的投影声明，管理器不会按工作进程模块名复制业务设置。

## 兼容与切回

独立配方与直接构建的 wheel 均只收录 `src/ghrah_service_manager/`。旧适配器 `ghrah_service_manager_legacy` 仅供历史对照。新声明出错时拒绝启动。旧版应用未申请启动输入时，应继续使用已验收的配套旧组合。升级和回退按系统包修订及摘要选择配套的项目应用、管理器、mei 和工具链，保留实例数据、开机覆盖和运行意图。原生内核另按运行计划核验，不自动切换实现。
