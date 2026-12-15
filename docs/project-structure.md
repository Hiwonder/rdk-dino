# WonderDuck 项目结构

WonderDuck 是基于 Pollen Robotics Microduck 的双足机器人控制软件。主仓库由一个 Rust Cargo 工作区组织，共有 21 个包，其中 12 个提供可执行程序。`robotd` 是板端运动控制主进程，WonderDuck Studio 通过 Git 子模块引入。[中文 README](../README_zh.md) · [工作区清单](../Cargo.toml) · [子模块定义](../.gitmodules)

## Rust 源码

各包在自己的 `Cargo.toml` 中声明依赖。可执行程序通常从 `src/main.rs` 启动，共享库通常从 `src/lib.rs` 导出接口。[工作区清单](../Cargo.toml)

| 目录 | 职责与源码入口 |
| --- | --- |
| `robotd/` | 主控守护进程。`main.rs` 负责启动和进程间通信，`control.rs` 实现运动控制循环。其余模块处理标定、遥测、跟踪和辅助进程管理。[启动入口](../robotd/src/main.rs) · [控制循环](../robotd/src/control.rs) |
| `duck-control/`、`robotd-params/` | `duck-control` 提供舵机总线、IMU、硬件和仿真 I/O、ONNX 策略推理及安全限制。`robotd-params` 定义参数结构、默认值、校验规则和可编辑字段。[控制库](../duck-control/src/lib.rs) · [参数定义](../robotd-params/src/lib.rs) · [字段注册表](../robotd-params/src/registry.rs) |
| `padd/`、`pad-imu/`、`robotctl/` | `padd` 将按键和摇杆输入转换为运动指令，`pad-imu` 解算手柄姿态。`robotctl` 是设备端命令行工具，用于查看状态、配置参数和管理更新。[手柄入口](../padd/src/main.rs) · [姿态解算](../pad-imu/src/lib.rs) · [命令入口](../robotctl/src/main.rs) |
| `mediad/`、`duck-detect/`、`uyvy/` | `mediad` 负责音视频采集、GStreamer 管线、WebRTC 和取帧接口。`duck-detect` 提供视觉检测，`uyvy` 处理像素格式转换和旋转。[媒体管线](../mediad/src/pipeline.rs) · [检测库](../duck-detect/src/lib.rs) · [像素处理](../uyvy/src/lib.rs) |
| `btd/`、`duck-ble/`、`duckctl/`、`configd/` | `btd` 将 BLE 请求转发给设备端服务，`duck-ble` 定义 BLE 协议，`duckctl` 是开发机上的 BLE 客户端。`configd` 管理网络配置、设备身份和配对。[BLE 路由](../btd/src/route.rs) · [BLE 协议](../duck-ble/src/lib.rs) · [客户端](../duckctl/src/main.rs) · [配置服务](../configd/src/main.rs) |
| `kinematics/`、`odometry/` | `kinematics` 根据机器人模型计算正运动学，`odometry` 结合足底接触和 IMU 估计相对位移。[运动学](../kinematics/src/lib.rs) · [里程计](../odometry/src/lib.rs) |
| `tof/`、`pet-detect/`、`sounds/` | `tof` 提供 ToF 测距驱动及 `tofd` 服务。`pet-detect` 根据麦克风音频识别抚摸，`sounds` 提供鸭叫合成和乐谱播放。[测距](../tof/src/lib.rs) · [抚摸识别](../pet-detect/src/lib.rs) · [声音合成](../sounds/src/lib.rs) |
| `duck-ipc-proto/`、`updater/`、`duck-ether/` | `duck-ipc-proto` 定义服务间共享的 JSON-RPC 协议。`updater` 提供签名更新与回滚服务 `updaterd`。`duck-ether` 为多机器人仿真转发无线信标。[IPC 协议](../duck-ipc-proto/src/lib.rs) · [更新引擎](../updater/src/engine.rs) · [无线仿真](../duck-ether/src/main.rs) |

## 运行链路

- **手柄和网页控制。** `padd`、`webpadd` 和 Studio 后端通过 Unix 套接字 `/run/robotd.sock` 向 `robotd` 提交运动请求。`robotd` 根据启动参数、硬件配置和已安装的组件启动相应的辅助进程。[手柄进程](../robotd/src/gamepad_process.rs) · [Web 控制进程](../robotd/src/web_process.rs) · [Studio 进程](../robotd/src/studio_process.rs)
- **运动执行。** `robotd` 的控制线程读取传感器并结合运动指令运行策略，在安全限制下通过 `RobotIo` 向舵机下发关节目标。[控制循环](../robotd/src/control.rs) · [安全限制](../duck-control/src/safety.rs) · [I/O 接口](../duck-control/src/io.rs)
- **媒体和远程请求。** `mediad` 将摄像头画面经 WebRTC 发给浏览器，并把数据通道上的允许请求转发给对应的本地服务。[媒体管线](../mediad/src/pipeline.rs) · [WebRTC 请求路由](../mediad/src/route.rs)
- **设备启动。** 守护进程的基础 systemd 单元放在各包的 `systemd/` 目录。WonderDuck 镜像的 `robotd` 覆盖配置从安装目录下的 `target/release/robotd` 启动主控，读取 `/etc/robot/robotd.toml`，同时启用手柄进程。[基础单元](../robotd/systemd/robotd.service) · [镜像覆盖配置](../deploy/systemd/robotd.service.d/source.conf) · [参数模板](../deploy/robotd.toml)

## 部署、扩展与资源

| 路径 | 内容 |
| --- | --- |
| `Cargo.toml`、`Cargo.lock`、`.cargo/config.toml` | 分别定义工作区、锁定依赖和配置构建别名。工作区采用 Rust Edition 2024，声明最低 Rust 版本为 1.99。`cargo board` 通过 `cargo-zigbuild` 构建 ARM64 Linux 产物。[Cargo.toml](../Cargo.toml) · [Cargo.lock](../Cargo.lock) · [构建别名](../.cargo/config.toml) |
| `deploy/` | 板端配置模板、systemd 覆盖文件、udev 规则、设备树、音频驱动和发布公钥。[部署目录](../deploy/) |
| `scripts/`、`hooks/` | 安装、更新和设备维护脚本。中文 README 采用 `scripts/update.py` 更新已配置的镜像，由 `runtime_release.py` 安装签名运行包。`hooks/` 存放安装前后的钩子。[更新入口](../scripts/update.py) · [运行包脚本](../scripts/runtime_release.py) · [安装钩子](../hooks/) |
| `extensions/` | `network/` 存放 Python Wi-Fi 管理服务。`wonderduck_studio/` 记录 Studio 仓库的固定版本。[Wi-Fi 服务](../extensions/network/wifi-manager.service) · [子模块定义](../.gitmodules) |
| `assets/` | 开机、低电量和网络播报使用的 WAV 文件。[提示音资源](../assets/prompt-sounds/) |
| `docs/`、`README*.md`、`LICENSE` | `docs/usage/` 收录 TF 卡镜像备份、PS3 手柄配对等操作说明。根目录的中英文 README 提供项目和更新入口，`LICENSE` 记录许可证。[使用文档](usage/README.md) · [中文 README](../README_zh.md) · [英文 README](../README.md) · [许可证](../LICENSE) |
| `target/`、`.gitignore` | `target/` 存放编译产物和缓存。`.gitignore` 也排除了板端模型、标定和日志等本地数据。[忽略规则](../.gitignore) |

## 当前检出状态

整理本文前，`extensions/wonderduck_studio/` 子模块尚未初始化。工作区已有两份未跟踪的本地文档 `AGETNS.md` 和 `docs/system-changes.md`，分别记录项目说明和开发机系统变更。

工作区成员与可执行程序数量由 `cargo metadata --locked --offline --no-deps --format-version 1` 核对。运行链路依据本地源码和部署配置整理。
