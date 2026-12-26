<div align="center">

<img src="./docs/media/hero-rdk-dino.jpg" alt="幻尔科技 RDK-Dino 全栈开源双足恐龙机器人" width="100%" />

# RDK-Dino

**基于地瓜机器人 RDK X5 打造的面向强化学习与具身智能的全栈开源 15 自由度双足恐龙机器人**

[![License: Apache-2.0](https://img.shields.io/badge/Code-Apache--2.0-blue.svg)](LICENSE)
[![Models: CC BY-NC-SA 4.0](https://img.shields.io/badge/3D模型-CC%20BY--NC--SA%204.0-orange.svg)](https://github.com/Hiwonder/rdk-dino_rl/blob/main/LICENSE-RDKDINO-MODELS.md)
[![Rust Runtime](https://img.shields.io/badge/Runtime-Rust%20%2B%20ONNX-000000.svg?logo=rust)](#仓库模块架构)
[![Platform](https://img.shields.io/badge/Hardware-RDK%20X5%20%2B%20AT32-green.svg)](#核心硬件与规格参数)
[![RL Stack](https://img.shields.io/badge/RL-MuJoCo%20Warp%20%2B%20PPO-FF7A2F.svg)](https://github.com/Hiwonder/rdk-dino_rl)
[![Online Simulator](https://img.shields.io/badge/在线仿真器-立即体验-brightgreen.svg)](https://wonderrl.hiwonder.com.cn/RDKDino/Simulator/)

[**体验在线仿真器**](https://wonderrl.hiwonder.com.cn/RDKDino/Simulator/) · [**RDK-Dino Studio**](https://github.com/Hiwonder/rdk-dino_studio) · [**RDK-Dino RL**](https://github.com/Hiwonder/rdk-dino_rl) · [**更新与部署指南**](docs/update-and-deployment_zh.md) · [**中文社区**](https://forum.hiwonder.com.cn/)

[English](README.md) | **简体中文**

</div>

---

## 产品理念

**不同于功能固化、源码封闭的消费级娱乐机器人，RDK-Dino 是一款面向强化学习与具身智能学习、教学与科研的全栈开源双足恐龙机器人平台。** 具身智能与双足强化学习（RL）不应被封闭的黑盒硬件或高昂的科研门槛阻挡。**RDK-Dino** 坚持 **成品整机交付、开箱即用，同时彻底开源核心软硬件栈**——涵盖板端 Rust 实时控制系统、免安装 Web 控制台以及基于 MuJoCo Warp 的 GPU 并发强化学习训练工程。

整机搭载 **地瓜机器人 RDK X5 Module（旭日 5，10 TOPS BPU）** 与 **AT32** 实时协处理器，全身配备 **15 个 HX-08LCM 空心杯磁编码智能总线舵机**，兼具强劲端侧算力与高响应动态双足运动能力。开发者开机数分钟即可通过浏览器操控六套内置强化学习策略，也可以在 `rdk-dino_rl` 中自主训练全新步态与动作，并将导出的 `.onnx` 模型直接下发至实体恐龙真机运行。

---

## 核心卖点与技术优势

- **高算力异构双脑架构（RDK X5 + AT32）**：搭载 **地瓜机器人 RDK X5 Module（旭日 5）** 八核 ARM Cortex-A55 Linux 主控（集成 `10 TOPS BPU` 端侧算力、硬件 H.264 低延迟 WebRTC 图传、端侧视觉推理与 `50 Hz` ONNX 策略推理），协同 **AT32** 实时协处理器专职高频串行总线舵机通信与 IMU 姿态同步。
- **空心杯磁编码舵机与高强度金属承重结构**：全身 15 自由度采用 **HX-08LCM** 空心杯磁编码智能总线舵机（`8 kg·cm` 扭矩、`0.06 s/60°` 响应、不锈钢齿轮、金属主副舵盘），配合**双轴支撑硬质铝合金承重框架**与防滑脚垫，结构虚位小，经得起强化学习实机测试的反复跌倒冲击。
- **完整 Sim-to-Real 闭环**：基于 MuJoCo Warp 与 PPO，通过 **[rdk-dino_rl](https://github.com/Hiwonder/rdk-dino_rl)** 完成数千环境并发训练与 CPU 网页回放验证，导出 `.onnx` 即可经 **[RDK-Dino Studio](https://github.com/Hiwonder/rdk-dino_studio)** 上传至真机按 `50 Hz` 直接运行，无需重新编译固件。
- **多模态端侧感知与声学交互**：集成 `800 万像素` 广角 MIPI CSI 摄像头（`IMX219`，硬件 H.264 `960p30` 4:3 图传）、`VL53L0X`（`TOF200C`，最远 `2 m`）激光测距传感器、`QMI8658` 六轴 IMU，以及 `TLV320AIC3104` 音频编解码器、麦克风与扬声器，支持视觉巡线、目标/行人跟随、ToF 避障与开机网络播报、趣味恐龙音效互动。
- **免安装 Web 控制台 & 手柄操控**：开机连接 Wi-Fi 即可打开 **[RDK-Dino Studio](https://github.com/Hiwonder/rdk-dino_studio)**（`http://<设备IP>:8090`），一站式实现低延迟图传、虚拟摇杆操控、三维姿态数字孪生、舵机调试、IMU 标定、动作组编辑、在线模型更新与带回滚保护的 OTA 升级，同时支持蓝牙 PS3 手柄控制。
- **出厂即标定，六大 RL 策略开箱即玩**：整机成品发货、无需组装，内置行走（`walk`）、自主起身（`stand`）、坐站切换（`sitstand`）、地面拾取（`ground_pick`）、左踢球（`kick_left`）与右踢球（`kick_right`）六套标准策略。

---

## 实机动作演示

以下动作均直接运行在实体 **RDK-Dino** 恐龙机器人上，涵盖动态行走、抗扰自平衡、摔倒自主起身、坐站切换、动态踢球、地面拾取，以及 ToF 避障与视觉巡线等实机能力：

<table>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/motion-walking.gif" alt="RDK-Dino 动态双足行走" width="100%" /><br />
      <b>动态双足行走</b><br />
      <sub>50 Hz 闭环控制 · 全向速度与头部姿态稳定跟踪</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/motion-self-balancing.gif" alt="RDK-Dino 动态抗扰自平衡" width="100%" /><br />
      <b>抗扰动态自平衡</b><br />
      <sub>面对外部推力冲击快速调整落足并保持站立平衡</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/motion-fall-recovery.gif" alt="RDK-Dino 摔倒自主起身" width="100%" /><br />
      <b>摔倒自主起身</b><br />
      <sub>支持俯卧、仰卧、侧卧等多种姿态自主恢复站立</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/motion-sit-stand.gif" alt="RDK-Dino 坐站切换" width="100%" /><br />
      <b>坐站平滑切换</b><br />
      <sub>强化学习控制坐姿与站姿之间自然流畅过渡</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/motion-ball-kicking.gif" alt="RDK-Dino 动态踢球" width="100%" /><br />
      <b>动态踢球</b><br />
      <sub>单腿动态支撑平衡 · 支持左/右脚踢球策略</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/motion-object-grasping.gif" alt="RDK-Dino 嘴部地面拾取" width="100%" /><br />
      <b>嘴部地面拾取</b><br />
      <sub>协调下蹲、张嘴精准夹取目标物体并稳健起身</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/motion-obstacle-avoidance.gif" alt="RDK-Dino ToF 激光避障" width="100%" /><br />
      <b>ToF 激光避障</b><br />
      <sub>VL53L0X 激光测距实时感知障碍物并自主转向避让</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/motion-line-following.gif" alt="RDK-Dino 视觉巡线行走" width="100%" /><br />
      <b>视觉巡线行走</b><br />
      <sub>IMX219 广角摄像头实时识别引导线并稳定跟踪</sub>
    </td>
  </tr>
</table>

---

## 在线浏览器仿真器（免安装即开即玩）

直接在浏览器中**快速体验**双足强化学习动作策略，无需安装软件或独立显卡（自行训练 RDK-Dino 新策略后的本地仿真验证请使用 **[rdk-dino_rl](https://github.com/Hiwonder/rdk-dino_rl)** 中的 `rdk_dino_web_replay.py`）：

- **在线仿真器入口**：https://wonderrl.hiwonder.com.cn/RDKDino/Simulator/

<table>
  <tr>
    <td align="center" width="50%">
      <a href="https://wonderrl.hiwonder.com.cn/RDKDino/Simulator/">
        <img src="./docs/media/simulator-title-zh.jpg" alt="RDK-Dino 在线仿真器首页" width="100%" />
      </a><br />
      <sub>浏览器在线仿真器首页</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://wonderrl.hiwonder.com.cn/RDKDino/Simulator/">
        <img src="./docs/media/simulator-arena-zh.jpg" alt="RDK-Dino MuJoCo WASM 实时物理场" width="100%" />
      </a><br />
      <sub>浏览器内 MuJoCo 物理引擎 + 50 Hz ONNX 策略控制</sub>
    </td>
  </tr>
</table>

---

## 支持多种操控方式

**RDK-Dino** 支持 **PS3 蓝牙手柄控制**、**手机 APP 控制（iOS / Android）** 以及免安装 **[RDK-Dino Studio](https://github.com/Hiwonder/rdk-dino_studio)** 网页控制台，兼顾趣味互动把玩、多人对战与专业调试。

<table>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/control-gamepad.jpg" alt="RDK-Dino 手柄控制" width="100%" /><br />
      <b>手柄控制</b><br />
      <sub>PS3 蓝牙手柄双摇杆操控行走与头姿，一键触发 RL 动作（<a href="docs/update-and-deployment_zh.md#rdk-x5-的-ps3-手柄连接">配对指南</a>）</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/control-app.jpg" alt="RDK-Dino 手机 APP 控制" width="100%" /><br />
      <b>手机 APP 控制</b><br />
      <sub>iOS / Android 手机直连操控，轻松实现趣味互动与双机足球对战</sub>
    </td>
  </tr>
</table>

<div align="center">
  <img src="./docs/media/studio-console-zh.jpg" alt="RDK-Dino Studio 网页控制台" width="100%" />
  <p><em><b>RDK-Dino Studio 网页控制台（:8090）：</b>低延迟 4:3 WebRTC 图传、双虚拟摇杆、一键动作库、嘴部开合与恐龙音效、ToF 自动避障与实时状态遥测。</em></p>
</div>

---

## RDK-Dino 全栈开源生态

本仓库（`Hiwonder/rdk-dino`）是机器人的**板端核心运行时与控制中枢**。整个 RDK-Dino 开源生态由 3 个紧密协同的仓库组成：

| 组件 | 仓库 / 入口 | 定位与职责 | 开源协议 |
| :--- | :--- | :--- | :--- |
| **板端控制运行时** | **[Hiwonder/rdk-dino](https://github.com/Hiwonder/rdk-dino)** *（本仓库）* | Rust 实时主控守护进程 `robotd`、ONNX 策略推理、总线舵机驱动、IMU/BLE/PS3 手柄/ToF 与 X5 硬件 WebRTC 图传 | Apache-2.0 |
| **Web 控制台 (Studio)** | **[Hiwonder/rdk-dino_studio](https://github.com/Hiwonder/rdk-dino_studio)** | Web 控制台（`:8090`）：运动控制、3D 姿态监控、舵机与 IMU 标定、动作编辑、OTA 升级与 `.onnx` 模型部署 *（子模块）* | AGPL-3.0 |
| **强化学习训练工程** | **[Hiwonder/rdk-dino_rl](https://github.com/Hiwonder/rdk-dino_rl)** | MuJoCo Warp + `mjlab` + `rsl_rl` PPO 训练、RDK-Dino MJCF/网格模型、BAM 执行器建模、网页回放与 ONNX 导出 | Apache-2.0 / CC BY-NC-SA 4.0 |
| **在线浏览器仿真器** | **[wonderrl.hiwonder.com.cn](https://wonderrl.hiwonder.com.cn/RDKDino/Simulator/)** | 免安装浏览器快速体验双足 RL 动作策略 | — |

```mermaid
flowchart LR
    RL["rdk-dino_rl<br/>(MuJoCo Warp PPO 训练与网页回放)"] -->|"导出并上传 *.onnx"| Studio["rdk-dino_studio<br/>(Web 控制台 :8090)"]
    Studio <-->|"JSON-RPC / WebRTC"| Runtime["rdk-dino<br/>(板端 Rust robotd · 50 Hz · RDK X5)"]
    Runtime --> Robot["RDK-Dino 实体恐龙机器人<br/>(15 自由度 · RDK X5 + AT32)"]
    Sim["在线浏览器仿真器<br/>(免安装快速体验)"] -.->|"直观体验 RL 运动能力"| Robot
```

---

## 核心硬件与规格参数

<table>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/hw-rdk-x5.jpg" alt="地瓜机器人 RDK X5 Module（旭日 5）核心板" width="100%" /><br />
      <b>地瓜机器人 RDK X5 Module（旭日 5）</b><br />
      <sub>八核 Cortex-A55 Linux · 10 TOPS BPU · 硬件 H.264 编码与 ONNX 推理</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/hw-at32.jpg" alt="AT32 协处理器与供电板" width="100%" /><br />
      <b>AT32 实时协处理器与供电管理板</b><br />
      <sub>高频舵机总线轮询 · IMU 姿态采集 · 7–12 V 宽压供电管理</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/hw-servos.jpg" alt="HX-08LCM 空心杯磁编码总线舵机" width="100%" /><br />
      <b>HX-08LCM 空心杯磁编码总线舵机</b><br />
      <sub>磁编码反馈 · 8 kg·cm 扭矩 · 0.06 s/60° · 不锈钢齿轮与金属舵盘</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/hw-frame.jpg" alt="RDK-Dino 双轴支撑铝合金承重框架" width="100%" /><br />
      <b>双轴支撑金属承重框架</b><br />
      <sub>双轴轴承固定减少虚位 · 阳极氧化金属支架抗跌落冲击</sub>
    </td>
  </tr>
</table>

<div align="center">
  <img src="./docs/media/unboxing-rdk-dino.jpg" alt="RDK-Dino 开箱体验" width="88%" />
  <p><em><b>成品整机交付、开箱即用：</b>出厂完成标定并预装六大强化学习策略，上电连网即可通过浏览器立即体验。</em></p>
</div>

### 详细硬件参数

| 项目 | 参数详情 |
| :--- | :--- |
| **产品名称** | 幻尔科技 RDK-Dino 全栈开源双足恐龙机器人 |
| **主体结构与外观** | 双轴支撑硬质铝合金承重框架 + 模块化 3D 打印恐龙外壳（黑橙经典配色） |
| **自由度** | `15 自由度`（双腿各 5 DOF + 头颈 4 DOF + 嘴部 1 DOF） |
| **关节舵机** | 15× `HX-08LCM` 空心杯磁编码智能总线舵机（`8 kg·cm`、`0.06 s/60°`、不锈钢齿轮、`1 Mbps` 半双工串口总线） |
| **主控平台** | **地瓜机器人 RDK X5 Module（旭日 5）**——八核 ARM Cortex-A55、`10 TOPS BPU`、Ubuntu 22.04 LTS（`aarch64`） |
| **协处理器** | `AT32` 实时协处理器（总线 ID `200`），负责高频舵机总线通信与传感器同步 |
| **传感器与音频** | `800 万像素` 广角 MIPI CSI 摄像头（`IMX219`，`960p30` 4:3 硬件 H.264 图传）、`QMI8658` 六轴 IMU、`VL53L0X`（`TOF200C`，最远 `2 m`）激光测距、`TLV320AIC3104` 音频编解码器、麦克风与扬声器 |
| **内置 RL 策略** | `50 Hz` ONNX Runtime 运行：`walk`、`stand`、`sitstand`、`ground_pick`、`kick_left`、`kick_right`（支持在线模型更新） |
| **通信与软件** | Wi-Fi（AP/STA）、BLE、蓝牙 PS3 手柄、WebRTC；**RDK-Dino Studio** Web 控制台（`:8090`）、`rdk-dino_rl` |

---

## 仓库模块架构

本仓库为 Rust Workspace，包含机器人板端各守护进程、驱动模块与调试工具：

| 目录 / Crate | 功能说明 |
| :--- | :--- |
| `robotd/`、`dino-control/` | 机器人控制核心守护进程、`50 Hz` ONNX 策略推理主循环、HX 舵机总线与 IMU 传感采集 |
| `robotd-params/`、`kinematics/`、`odometry/` | `robotd` 启动参数校验与默认配置、运动学定义、里程计估计 |
| `mediad/`、`uyvy/`、`dino-detect/`、`pet-detect/` | RDK X5 MIPI IMX219 硬件 H.264 编码与 WebRTC 推流、取帧接口与端侧视觉检测 |
| `btd/`、`dino-ble/`、`padd/`、`pad-imu/` | 低功耗蓝牙 GATT JSON-RPC 通信协议与 PS3 / 无线手柄控制映射 |
| `configd/`、`tof/`、`sounds/`、`dino-ipc-proto/` | Wi-Fi 与设备标识服务、`VL53L0X` ToF 测距（`tofd`）、提示音管理与服务间 IPC 契约 |
| `updater/`、`robotctl/`、`dinoctl/` | 带签名校验与回滚保护的 OTA 更新器（`updaterd`）以及本机 / BLE CLI 工具 |
| `extensions/rdk-dino_studio/` | Git 子模块，指向 [RDK-Dino Studio](https://github.com/Hiwonder/rdk-dino_studio)（`:8090` 控制台与 `webpadd`） |
| `deploy/`、`scripts/`、`assets/` | Systemd 服务配置、`robotd.toml`、X5 媒体/配网脚本及恐龙音效、开机与网络播报音频资源 |

---

## 更新、编译与部署指南

OTA 在线/离线升级、电脑交叉编译（`cargo-zigbuild`）、RDK X5 部署说明、PS3 蓝牙手柄配对以及串口通信故障恢复的完整命令与步骤已整理至独立文档：

| 文档章节 | 说明 | 入口 |
| :--- | :--- | :--- |
| **OTA 更新与恢复** | 通过 Studio（`0.2.0+`）在线/离线升级，或终端执行 `update.py` 更新 | [更新与部署](docs/update-and-deployment_zh.md#更新与部署) |
| **在电脑上交叉编译** | 在 x86-64 Ubuntu / WSL 2 上交叉编译 ARM64 程序与 Studio 前端并推送至 RDK X5 | [交叉编译指南](docs/update-and-deployment_zh.md#在电脑上交叉编译) |
| **PS3 手柄蓝牙配对** | RDK X5（Ubuntu 22.04 / BlueZ）连接 PS3 手柄步骤与故障排查 | [PS3 手柄连接](docs/update-and-deployment_zh.md#rdk-x5-的-ps3-手柄连接) |
| **X5 运行与图传技术文档** | RDK X5 板端服务部署变更与 IMX219 硬件 H.264 WebRTC 图传架构记录 | [X5 部署记录](docs/x5-runtime-deployment.md) · [X5 图传文档](docs/x5-studio-video.md) |
| **状态读取故障恢复** | 串口读取异常时的保护与排查恢复说明 | [恢复状态读取故障](docs/update-and-deployment_zh.md#恢复状态读取故障) |

---

## 代码镜像与交流社区

- **GitHub 主仓库**：https://github.com/Hiwonder/rdk-dino
- **Gitee 国内镜像**：https://gitee.com/hiwonder_official/rdk-dino
- **中文交流社区**：https://forum.hiwonder.com.cn/

---

## 开源协议

- 本仓库核心运行时源码采用 [Apache-2.0 License](LICENSE) 开源。
- 子模块 `extensions/rdk-dino_studio` 采用 [AGPL-3.0 许可证](https://github.com/Hiwonder/rdk-dino_studio/blob/main/LICENSE)。
- [rdk-dino_rl](https://github.com/Hiwonder/rdk-dino_rl/blob/main/LICENSE-RDKDINO-MODELS.md) 与 Studio 三维视图中的 RDK-Dino 三维结构模型采用 **CC BY-NC-SA 4.0** 协议。

## 致谢

- [WonderDuck](https://github.com/Hiwonder/wonderduck)
- [MicroDuck](https://github.com/pollen-robotics/microduck)
- [MjLab](https://github.com/mujocolab/mjlab)
- [MuJoCo](https://github.com/google-deepmind/mujoco)
- [BAM](https://github.com/Rhoban/bam)
