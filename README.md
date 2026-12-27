# ghrah-service-manager

Service Manager 是 ghrah 的服务管理器。它从已安装的运行计划启动内核和服务，执行开机策略，处理服务控制请求并在退出时回收进程。Python 包为 `ghrah_service_manager`，命令行为 `ghrah-servicectl`。

## 独立构建与验证

按[独立交付说明](docs/delivery.md)准备 Kernel 交付目录、本地依赖和构建工具。在 Linux x86_64 的干净检出中执行以下命令。输出目录须尚未创建。

```sh
uv run --no-project --offline --python 3.15.2 python -I -B tools/deliver.py \
  --kernel "$KERNEL" --wheelhouse "$WHEELS" --out "$OUTPUT"
(cd "$OUTPUT" && sha256sum -c SHA256SUMS)
```

交付过程在临时环境中安装两个 wheel，验证服务图、配置申请、内核入口、实例策略与停机回执。可额外指定 `--mei "$MEI" --toolchain "$TOOLCHAIN"` 只读比对下游规则。独立交付无需应用、桌面或原生内核源码。

## 从源码安装 ghrah 上游主发行版

主发行版选版、构建与安装媒介由 [ghrah 发行仓](https://github.com/ghrah-org/ghrah)维护。使用发行仓核验过的完整组合安装实例。独立交付的管理器需要与 Kernel 及申请启动输入的项目服务配套使用。

- [实例管理与原生内核验证](docs/runtime.md)说明开机策略、运行意图、控制命令和原生进程验证。
- [服务声明规范](docs/service-manifest.md)说明服务契约和离线规则的维护方式。
- [开发约定](AGENTS.md)列出仓库边界及修改后的检查项。

## 许可与署名

本仓项目源码采用 [Apache-2.0](LICENSE)。[REUSE.toml](REUSE.toml) 沿用原仓的版权声明，文件头和相邻 `.license` 文件中的明确标注优先。外部依赖和随附材料各自保留上游许可。

本仓的 Git 历史保留了 chenxya、AndrewY 的署名。完整贡献记录见 `git log`。此处按历史记录致谢，版权归各自权利人所有。
