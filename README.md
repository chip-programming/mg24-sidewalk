# BRD2703A Amazon Sidewalk BLE 原型

目标硬件：**BRD2703A xG24 Explorer Kit / EFR32MG24B210F1536IM48**。

固件在 GitHub Actions 构建，使用本机已有的 Commander 烧录。BRD2703A 已通过烧录和 BLE 启动检查。AWS 设备身份和网关入网留待后续验证。

## 已通过的构建和启动检查

**2026-11-28：[运行 46110888352](https://github.com/chip-programming/mg24-sidewalk/actions/runs/46110888352) 构建成功，并在 BRD2703A Rev A02 上通过启动检查。** 固件对应提交 `99e06e80447dab57545cddc2065c0484ccbd42ec`。

- 下载 S37、HEX、ELF `.out`、MAP、清单和版本锁文件。[应用固件包](https://github.com/chip-programming/mg24-sidewalk/actions/runs/46110888352/artifacts/15249707751)
- 查看安装/编译日志、生成配置和 16 KiB FreeRTOS 堆检查。[构建诊断包](https://github.com/chip-programming/mg24-sidewalk/actions/runs/46110888352/artifacts/15249513240)
- 已核对实际编译目标 `EFR32MG24B210F1536IM48`、`SL_BLE_SUPPORTED`，未启用 FSK/CSS；BTN0 为 PB2，无 BTN1。
- 四个应用产物下载到本机后，文件长度和 SHA-256 均与 `manifest.json` 一致。

S37 SHA-256 为 `1c54a9392e4cc0bf42cbf00ccc2871e65f20f76a28cbbeb98beb6c5fa237e1c9`。

启动日志依次出现 `platform initialized`、`BLE init done`、`sidewalk started, link mask: 1` 和 `main task started`。日志也记录了制造存储为空、设备处于 `not ready`。BLE 单链路启动时出现连接策略和多链路策略不受支持的警告，之后仍到达链路启动和主任务启动。

旧版运行 `46108853824` 的配置合并覆盖了带板级条件的 FreeRTOS 堆项，实际堆为 8 KiB，板端触发了分配失败。当前构建保留上游 xG24 BLE 的 16 KiB 堆配置，并检查链接符号大小。Flash 链接占用为 348,476 B，约 22.27%。后续测试再测运行时内存余量。

## 运行构建

1. 打开 [Build BRD2703A BLE](https://github.com/chip-programming/mg24-sidewalk/actions/workflows/build.yml)。
2. 选择 **Run workflow → main → Run workflow**。修改构建脚本、工作流或依赖清单后推送 `main` 也会触发构建。
3. 等待 `Install SDK and build tools`、`Generate and build BRD2703A BLE` 和 `Upload application firmware` 都成功。
4. 在该次运行的 **Artifacts** 下载 `brd2703a-sidewalk-ble-<提交 SHA>`。只有诊断包时，不能认为已产出固件。
5. 解压后核对 `manifest.json` 中的板号、MCU、提交 SHA 和各文件 SHA-256。固件包保留 30 天，到期后可重新构建。

无需 AWS Secret、Silicon Labs Secret 或连接 USB 开发板。当前公开 SDK 安装已在干净的 GitHub runner 上验证，无须芯科登录。若未来下载权限改变，安装步骤会失败，不能用空产物冒充构建成功。

## 工程与适配

`ci/build.py` 从官方安装包中的 **Hello Neighbor** 生成工程，不在仓库复制整个 SDK。使用真实 `brd2703a` 板级组件和 MG24 内置 BLE，无须 SX1262/LR1110。

适配脚本明确选单个 BTN0，移除外置 sub-GHz 组件和桌面 Assistant 集成，把默认链路设为 BLE，并移除该示例对 BRD2703 的界面过滤。随后检查生成的组件目录，确保 BLE 和 BTN0 存在、BTN1 和 sub-GHz 不存在。没有使用 `--force` 跳过 SLC 错误。

官方 2.9.3 安装包仍带 BRD2703 示例过滤；本仓库是实验性板级适配，不能据此声称官方对本板的完整认证。编译、实机启动、BLE 注册、上下行、掉电恢复分别验收。

## 版本和产物

- SLT 1.2.3-109，下载后校验固定 SHA-256。
- Simplicity SDK 2026.6.2、Amazon Sidewalk 2.9.3。
- SLC、ARM GCC、Java、CMake、Ninja、Commander 使用 SLT 安装的工具。
- `pkg.slt` 定义依赖，SLT 生成的 `pkg.lock` 记录完整版本；有锁文件时优先按锁文件安装。

应用包包括生成的 S37/HEX、ELF（`.out` 或 `.elf`）、MAP、`manifest.json` 和 `pkg.lock`。以实际产物为准，不保证每种扩展名都生成。诊断包包含安装/编译日志、原始与适配后的 SLCP、关键生成配置。

失败时先看失败步骤及 `brd2703a-build-diagnostics`。安装失败检查包版本/下载；生成失败检查板级组件；编译失败查看第一条编译或链接错误，避免仅根据末尾 Python traceback 判断原因。

## 与后续接入的关系

固件包只包含应用，不包含设备制造身份（MFG）、证书私钥、AWS 凭据或注册状态。没有身份的应用不能完成真实 Sidewalk 注册。后续按“实机启动 → AWS 资源 → 本地生成与烧录身份 → 网关注册/同步 → 上下行 → 掉电恢复”推进。

## 官方依据

- [Silicon Labs SLT installation](https://docs.silabs.com/simplicity-installer-slt/latest/slt-cli/slt-getting-started-slt-cli-first-time-installation-setup)
- [Reproducible SLC build environment](https://docs.silabs.com/simplicity-slc/6.0.22/slc-common-workflows/create-a-reproducible-build-environment)
- [Headless CI/CD](https://docs.silabs.com/simplicity-slc/6.0.22/slc-common-workflows/automate-builds-with-cicd)
- [Commander post-build](https://docs.silabs.com/simplicity-commander/latest/simplicity-commander-commands/post-build-command)
- [BRD2703A hardware](https://www.silabs.com/development-tools/wireless/efr32xg24-explorer-kit)
