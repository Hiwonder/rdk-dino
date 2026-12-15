# WonderDuck 开发机系统变更记录

2026-11-19，用户 `sunrise` 在 D-Robotics X5 MD V0.2（Ubuntu 22.04.5 LTS，ARM64）上为 WonderDuck 提交 `f9617fe` 安装了开发工具链。系统级变更只有一个开发包，其余工具和 SDK 均安装在用户主目录。

## 系统软件包

`/var/log/dpkg.log` 记录了当天 19:51:40 新增的 `libudev-dev:arm64`，版本为 `249.11-0ubuntu3.16`，与本机 `libudev1:arm64` 完全一致。它提供 `/usr/include/libudev.h`、`/usr/lib/aarch64-linux-gnu/libudev.so` 和 pkg-config 文件，供 `padd` 的 Linux 手柄后端编译链接。安装包取自 2025-06-15 的 Ubuntu 快照，安装前校验了仓库签名和包的 SHA-256。[Ubuntu 快照](https://snapshot.ubuntu.com/ubuntu/20250615T000000Z/)

## 用户目录里的新增内容

| 组件 | 版本与位置 | 用途与影响 |
| --- | --- | --- |
| Rust | rustup 1.29.3，Rust/Cargo 1.99.0。工具链在 `~/.rustup/`，命令入口在 `~/.cargo/bin/` | 将 `1.99.0-aarch64-unknown-linux-gnu` 设为当前用户默认工具链，包含 rustfmt 和 Clippy。Cargo 下载的依赖保存在 `~/.cargo/registry/` 和 `~/.cargo/git/`。 |
| 交叉编译与构建工具 | Zig 0.14.1、cargo-zigbuild 0.24.1、Meson 1.12.1、Ninja 1.13.2，安装在 Python 虚拟环境 `~/.local/share/wonderduck-dev/tools/` | `~/.local/bin/` 新增了这些工具和 Rust 命令的符号链接。仓库的 `cargo board` 用 Zig 构建面向 ARM64、glibc 2.31 的程序。 |
| GStreamer 开发库 | 1.22.12，安装在 `~/.local/share/wonderduck-dev/gstreamer-1.22.12/` | `mediad` 要求 GStreamer 1.22。从上游源码编译核心库、gst-plugins-base 和 gst-plugins-bad，提供 App、Video、WebRTC 接口，以及 `gst-inspect-1.0`、`gst-launch-1.0`。 |
| 板端链接验证 | `~/.local/share/wonderduck-dev/board-include/` 和 `~/.local/share/wonderduck-dev/board-libs/` | 这些目录中的符号链接指向系统已有的 ARM64 头文件和库，用于验证 Zig 能链接 libudev 与媒体依赖。 |

Studio 前端按主仓库锁定的提交 `86f31bf` 检出到用户缓存，使用 Node.js 24.22.3 和 npm 11.19.1 生成网页。随后通过 nvm 0.41.0 在默认目录 `~/.nvm/` 重新安装了同版本的 Node.js、npm、npx 和 Corepack。Pi 启动时选择 nvm 的 `default` 别名，当前 Node 可执行文件为 `~/.nvm/versions/node/v24.22.3/bin/node`。

## 如何启用及确认环境

在新终端运行以下命令。最后两行应分别显示默认 Rust 工具链 `1.99.0-aarch64-unknown-linux-gnu` 和 GStreamer 版本 `1.22.12`。

```bash
cd ~/wonderduck
source ~/.local/share/wonderduck-dev/env.sh
rustup show active-toolchain
pkg-config --modversion gstreamer-webrtc-1.0
```

`env.sh` 为当前 Shell 及其子进程设置 `PATH`、`PKG_CONFIG_PATH` 和 `LD_LIBRARY_PATH`，让构建工具找到用户 SDK。`GST_REGISTRY_1_0` 默认使用 `~/.cache/wonderduck-dev/` 下的独立插件缓存。为适应 X5 的 3 GiB 内存和本机下载环境，脚本将 `CARGO_BUILD_JOBS` 默认设为 `2`，将 `CARGO_HTTP_MULTIPLEXING` 默认设为 `false`。关闭该终端即可结束这次 Shell 环境设置。

## 磁盘占用与验证记录

安装完成时，`du -sh` 显示 `~/.local/share/wonderduck-dev/` 占 371 MiB，`~/.rustup/` 占 521 MiB，`~/.cargo/` 占 477 MiB。安装缓存 `~/.cache/wonderduck-dev/` 占 469 MiB，仓库构建目录 `~/wonderduck/target/` 占约 1.2 GiB。这些数值是当时各目录的总占用。Zig 的编译缓存另存于 `~/.cache/zig/`，cargo-zigbuild 的辅助文件位于 `~/.cache/cargo-zigbuild/`。

本次日志集中在 `~/.cache/wonderduck-dev/install-53rpaQGS/`。

| 验证项 | 结果 | 日志文件 |
| --- | --- | --- |
| Rust 工作区 | `cargo check --locked --workspace` 通过，随后使用 `--offline` 复查通过，覆盖全部 21 个成员。 | `workspace-check.log` |
| 板端交叉编译 | `cargo board` 构建的 `duck-ether` 和 `padd` 均能在 X5 上启动。两份 ELF 引用的最高 glibc 符号版本均为 `GLIBC_2.30`。 | `repo-build.log`、`board-padd.log` |
| 媒体开发库 | 测试程序成功链接 GStreamer 核心、App、Video、WebRTC 和 libudev，运行时报告 GStreamer 1.22.12。 | `board-sdk-verified.log` |
| Studio 前端 | 在锁定版本的副本中执行 `npm ci` 和 `npm run build`，Vite 6.4.3 成功生成生产页面。 | `studio-mirror-build.log` |

以上验证在 X5 开发机上完成。摄像头、手柄和关节控制的端到端联调仍需在目标机器人上进行。

## 2026-11-21 PS3 手柄无线兼容设置

在 X5 上将 `/etc/bluetooth/input.conf` 的 `[General]` 改为显式设置 `ClassicBondedOnly=false`，并重启了 `bluetooth.service`。原配置备份为 `/etc/bluetooth/input.conf.before-ps3.axMnKr`。该设置会持续放宽板子对经典蓝牙输入设备的认证要求。

临时启用同一设置时，`bluetoothctl` 报告手柄已连接，`udevadm` 确认 `/dev/input/js0` 来自蓝牙，`jstest` 收到了摇杆输入。恢复默认认证后再次出现 PIN 请求，且没有生成手柄输入节点。持久化并重启服务后，手柄再次显示 `Connected: yes`，输入节点 `/dev/input/js0` 的 `ID_BUS=bluetooth`。连接验证和恢复步骤见 [PS3 手柄连接](usage/ps3-controller.md#x5-的经典蓝牙兼容设置)。

## 2026-11-26 RDK X5 的 APT 定时任务与 CPU 限频

板端开机后补跑的 `apt-show-versions -i` 耗时约 1 分 42 秒，期间占用接近一个 CPU 核心。为减少后台负载，将软件包索引改为手动刷新，并把 CPU 频率上限由 1.5 GHz 降至 1.2 GHz。

- 通过 `sudo systemctl disable --now apt-show-versions.timer` 关闭每日版本缓存任务。在 `/etc/apt/apt.conf.d/99-local-manual-package-lists` 设置 `APT::Periodic::Update-Package-Lists "0";`，关闭 APT 定时索引刷新。手动执行 `sudo apt update` 成功后，原有的 `/etc/apt/apt.conf.d/20apt-show-versions` 钩子仍会运行 `apt-show-versions -i`。
- 在 `/etc/systemd/system/hobot-cpu-config.service.d/40-cpu-frequency-cap.conf` 将厂商开机服务设为 `Type=oneshot`。厂商脚本完成调频初始化后，`ExecStartPost` 将 `1200000` kHz 写入 `/sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq`。`policy0` 管理 CPU 0–7，检查时调度模式为 `powersave`，实际频率为 300 MHz。

在板端运行以下命令可复查配置与运行状态。

```bash
systemctl show apt-show-versions.timer -p UnitFileState -p ActiveState
apt-config shell UpdateInterval APT::Periodic::Update-Package-Lists
apt-config dump | grep -F 'apt-show-versions -i'
systemctl show hobot-cpu-config.service -p UnitFileState -p Result -p ExecStartPost
cat /sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq
```

板端确认定时器为 `disabled`、`inactive`，APT 定时刷新间隔为 `0`，手动更新钩子仍在有效配置中。启动 `hobot-cpu-config.service` 后，`ExecStartPost` 返回 0，CPU 上限读回为 `1200000` kHz。手动 APT 更新和整机重启尚未做端到端验证。

### 同日恢复 CPU 频率上限至 1.5 GHz

将 1.2 GHz 的开机覆盖配置移出 systemd 目录，备份到 `/var/backups/hobot-cpu-config.dS2TRv/40-cpu-frequency-cap.conf`。执行 `sudo systemctl daemon-reload` 后，厂商服务恢复为 `Type=simple`，`DropInPaths` 为空。将 `policy0` 的 `scaling_max_freq` 写回 `1500000` kHz，并在板端读回确认。调度模式为 `powersave`。
