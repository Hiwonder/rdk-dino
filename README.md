<div align="center">

<img src="./docs/media/hero-rdk-dino.jpg" alt="Hiwonder RDK-Dino Open-Source Bipedal Robot Dinosaur" width="100%" />

# RDK-Dino

**Fully Open-Source 15-DOF Bipedal Robot Dinosaur Powered by D-Robotics RDK X5 for Reinforcement Learning & Embodied AI**

[![License: Apache-2.0](https://img.shields.io/badge/Code-Apache--2.0-blue.svg)](LICENSE)
[![Models: CC BY-NC-SA 4.0](https://img.shields.io/badge/3D%20Models-CC%20BY--NC--SA%204.0-orange.svg)](https://github.com/Hiwonder/rdk-dino_rl/blob/main/LICENSE-RDKDINO-MODELS.md)
[![Rust Runtime](https://img.shields.io/badge/Runtime-Rust%20%2B%20ONNX-000000.svg?logo=rust)](#repository-architecture)
[![Platform](https://img.shields.io/badge/Hardware-RDK%20X5%20%2B%20AT32-green.svg)](#hardware--visual-showcase)
[![RL Stack](https://img.shields.io/badge/RL-MuJoCo%20Warp%20%2B%20PPO-FF7A2F.svg)](https://github.com/Hiwonder/rdk-dino_rl)
[![Online Simulator](https://img.shields.io/badge/Browser%20Sim-Try%20Live%20Demo-brightgreen.svg)](https://wonderrl.hiwonder.com/RDKDino/Simulator/)

[**Try Browser Simulator**](https://wonderrl.hiwonder.com/RDKDino/Simulator/) · [**RDK-Dino Studio**](https://github.com/Hiwonder/rdk-dino_studio) · [**RDK-Dino RL**](https://github.com/Hiwonder/rdk-dino_rl) · [**Update & Build Guide**](docs/update-and-deployment.md) · [**Community Forum**](https://forum.hiwonder.com/)

**English** | [简体中文](README_zh.md)

</div>

---

## Product Philosophy

**Unlike closed-source consumer entertainment robots with fixed behaviors, RDK-Dino is a full-stack open-source bipedal robotics platform built for reinforcement learning (RL) and embodied AI research.** Embodied AI and bipedal locomotion shouldn't stay locked behind black-box hardware or prohibitive lab setups. **RDK-Dino** is engineered around one conviction: **ship fully assembled and calibrated out of the box, while open-sourcing the entire software and RL stack — from onboard Rust real-time control and web console to GPU-accelerated MuJoCo Warp training.**

Powered by the **D-Robotics RDK X5 Module (Sunrise 5, 10 TOPS BPU)** paired with an **AT32** real-time co-processor and **15× HX-08LCM coreless magnetic-encoder bus servos**, RDK-Dino bridges high-performance edge AI perception with agile bipedal reinforcement learning. Developers can unbox it in minutes, control built-in RL policies straight from a browser, train custom gaits and skills in `rdk-dino_rl`, and hot-swap exported `.onnx` policies onto the physical robot with zero firmware reflashing.

---

## Why RDK-Dino: Key Advantages & Highlights

- **High-Compute Dual-Brain Architecture (RDK X5 + AT32)** — Combines the **D-Robotics RDK X5 Module (Sunrise 5)** octa-core ARM Cortex-A55 Linux computer (`10 TOPS BPU`, hardware H.264 WebRTC streaming, edge AI perception, 50 Hz ONNX policy inference) with a dedicated **AT32** real-time co-processor for deterministic high-frequency serial bus servo polling and IMU synchronization.
- **[Coreless Magnetic-Encoder Servos](https://www.hiwonder.com/products/hx-08lcm) & Dual-Axis Metal Frame** — Actuated by **15× [HX-08LCM](https://www.hiwonder.com/products/hx-08lcm)** coreless magnetic-encoder serial bus servos (`8 kg·cm` torque, `0.06 s/60°` speed, stainless steel gears, metal servo horns) mounted inside a **dual-axis anodized aluminum alloy load-bearing frame** with anti-slip foot pads — engineered to withstand repeated falls during RL experimentation.
- **Complete Sim-to-Real Closed Loop** — Train PPO policies across thousands of parallel environments in MuJoCo Warp via **[rdk-dino_rl](https://github.com/Hiwonder/rdk-dino_rl)**, verify them in CPU browser replay, and upload exported `.onnx` policies straight to RDK-Dino via **[RDK-Dino Studio](https://github.com/Hiwonder/rdk-dino_studio)** for `50 Hz` onboard inference.
- **Multimodal Edge Perception & Audio** — Equipped with an `8 MP` wide-angle MIPI CSI camera (`IMX219`, hardware H.264 `960p30` 4:3 low-latency FPV), `VL53L0X` (`TOF200C`, up to `2 m`) laser ranging sensor, `QMI8658` 6-axis IMU, and `TLV320AIC3104` audio codec with microphone & speaker — supporting visual line following, target/person tracking, ToF obstacle avoidance, and interactive voice/dinosaur sound effects.
- **Zero-Install Web Console & Gamepad Control** — Connect over Wi-Fi and open **[RDK-Dino Studio](https://github.com/Hiwonder/rdk-dino_studio)** (`http://<device-ip>:8090`) for live low-latency camera view, virtual joysticks, real-time 3D pose digital twin, servo & IMU calibration, visual action editing, online ONNX model updates, and rollback-safe OTA upgrades — plus Bluetooth PS3 gamepad support.
- **Ready Out of the Box, Open for Research** — Arrives pre-assembled and factory-calibrated with six ready-to-run RL policies (`walk`, `stand`, `sitstand`, `ground_pick`, `kick_left`, `kick_right`) while keeping every daemon, controller, web console, and RL task open source.

---

## See RDK-Dino in Action

Every movement below runs learned ONNX policies or onboard perception pipelines directly on physical **RDK-Dino** hardware:

<table>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/motion-walking.gif" alt="RDK-Dino Dynamic Bipedal Walking" width="100%" /><br />
      <b>Dynamic Bipedal Walking</b><br />
      <sub>50 Hz closed-loop velocity & head-pose tracking</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/motion-self-balancing.gif" alt="RDK-Dino Push Recovery and Self-Balancing" width="100%" /><br />
      <b>Push Recovery & Self-Balancing</b><br />
      <sub>Real-time disturbance rejection under external pushes</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/motion-fall-recovery.gif" alt="RDK-Dino Autonomous Fall Recovery" width="100%" /><br />
      <b>Autonomous Fall Recovery</b><br />
      <sub>Self-righting from prone, supine, or side falls</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/motion-sit-stand.gif" alt="RDK-Dino Sit-to-Stand Transition" width="100%" /><br />
      <b>Sit-to-Stand Transition</b><br />
      <sub>Smooth RL-controlled transitions between seated and standing poses</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/motion-ball-kicking.gif" alt="RDK-Dino Dynamic Ball Kicking" width="100%" /><br />
      <b>Dynamic Ball Kicking</b><br />
      <sub>Single-leg dynamic balance with left & right kick policies</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/motion-object-grasping.gif" alt="RDK-Dino Ground Object Pickup" width="100%" /><br />
      <b>Ground Object Pickup</b><br />
      <sub>Coordinated squat, jaw grasp & upright recovery</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/motion-obstacle-avoidance.gif" alt="RDK-Dino ToF Obstacle Avoidance" width="100%" /><br />
      <b>ToF Obstacle Avoidance</b><br />
      <sub>VL53L0X laser ranging for autonomous obstacle detection & turning</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/motion-line-following.gif" alt="RDK-Dino Visual Line Following" width="100%" /><br />
      <b>Visual Line Following</b><br />
      <sub>IMX219 wide-angle vision tracking along curved paths</sub>
    </td>
  </tr>
</table>

---

## Try It Live in Your Browser

Experience built-in bipedal RL policies directly in your browser with zero installation (no GPU required; to validate your newly trained RDK-Dino policies locally, use `rdk_dino_web_replay.py` in **[rdk-dino_rl](https://github.com/Hiwonder/rdk-dino_rl)**):

- **Online Simulator**: https://wonderrl.hiwonder.com/RDKDino/Simulator/

<table>
  <tr>
    <td align="center" width="50%">
      <a href="https://wonderrl.hiwonder.com/RDKDino/Simulator/">
        <img src="./docs/media/simulator-title-en.jpg" alt="RDK-Dino Browser Simulator Start Screen" width="100%" />
      </a><br />
      <sub>RDK-Dino Browser Simulator — Launch Screen</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://wonderrl.hiwonder.com/RDKDino/Simulator/">
        <img src="./docs/media/simulator-arena-en.jpg" alt="RDK-Dino Browser Simulator 3D Arena" width="100%" />
      </a><br />
      <sub>Live MuJoCo WASM Physics + 50 Hz ONNX Policy Control</sub>
    </td>
  </tr>
</table>

---

## Multiple Control Methods

Operate **RDK-Dino** flexibly across multiple interfaces — **Bluetooth PS3 Gamepad**, **Mobile App (iOS / Android)**, and the zero-install **[RDK-Dino Studio](https://github.com/Hiwonder/rdk-dino_studio)** web console.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/control-gamepad.jpg" alt="RDK-Dino Bluetooth PS3 Gamepad Control" width="100%" /><br />
      <b>PS3 Gamepad Control</b><br />
      <sub>Dual analog sticks for smooth walking & head pose, one-click RL skill buttons (<a href="docs/update-and-deployment.md#ps3-gamepad-pairing-on-rdk-x5">Pairing Guide</a>)</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/control-app.jpg" alt="RDK-Dino Mobile App Control" width="100%" /><br />
      <b>Mobile App Control</b><br />
      <sub>Intuitive iOS / Android App remote control for interactive play & multi-robot battles</sub>
    </td>
  </tr>
</table>

<div align="center">
  <img src="./docs/media/studio-console-zh.jpg" alt="RDK-Dino Studio Web Console" width="100%" />
  <p><em><b>RDK-Dino Studio Web Console (:8090):</b> Low-latency 4:3 WebRTC FPV feed, dual virtual joysticks, one-click RL skill triggers, mouth/audio controls, ToF obstacle avoidance & live telemetry.</em></p>
</div>

---

## RDK-Dino Open-Source Ecosystem

This repository (`Hiwonder/rdk-dino`) is the **onboard robot runtime and control core**. The full RDK-Dino stack is organized across three tightly coupled open-source repositories:

| Component | Repository / Link | Role in Ecosystem | License |
| :--- | :--- | :--- | :--- |
| **Onboard Control Runtime** | **[Hiwonder/rdk-dino](https://github.com/Hiwonder/rdk-dino)** *(this repo)* | Rust real-time control daemon (`robotd`), ONNX policy runner, servo bus, IMU, BLE/PS3 gamepad, ToF & X5 WebRTC (`mediad`) | Apache-2.0 |
| **Web Console (Studio)** | **[Hiwonder/rdk-dino_studio](https://github.com/Hiwonder/rdk-dino_studio)** | Zero-install web console (`:8090`) for motion control, 3D pose telemetry, IMU/servo calibration, action editing & `.onnx` deployment *(git submodule)* | AGPL-3.0 |
| **RL Training Stack** | **[Hiwonder/rdk-dino_rl](https://github.com/Hiwonder/rdk-dino_rl)** | MuJoCo Warp + `mjlab` + `rsl_rl` PPO training, RDK-Dino MJCF/CAD meshes, BAM actuator model, web replay & ONNX export | Apache-2.0 / CC BY-NC-SA 4.0 |
| **Online Simulator** | **[wonderrl.hiwonder.com](https://wonderrl.hiwonder.com/RDKDino/Simulator/)** | Zero-install browser sandbox for quick try-out of built-in policies | — |

```mermaid
flowchart LR
    RL["rdk-dino_rl<br/>(MuJoCo Warp PPO Training & Web Replay)"] -->|"Export & Upload *.onnx"| Studio["rdk-dino_studio<br/>(Web Console :8090)"]
    Studio <-->|"JSON-RPC / WebRTC"| Runtime["rdk-dino<br/>(Rust robotd @ 50 Hz · RDK X5)"]
    Runtime --> Robot["Physical RDK-Dino<br/>(15-DOF · RDK X5 + AT32)"]
    Sim["Online Browser Simulator<br/>(Quick Try-Out)"] -.->|"Explore RL Locomotion"| Robot
```

---

## Hardware & Visual Showcase

<table>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/hw-rdk-x5.jpg" alt="D-Robotics RDK X5 Module (Sunrise 5)" width="100%" /><br />
      <b>D-Robotics RDK X5 Module (Sunrise 5)</b><br />
      <sub>Octa-core Cortex-A55 Linux · 10 TOPS BPU · Hardware H.264 & ONNX Inference</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/hw-at32.jpg" alt="AT32 Co-Processor Power Board" width="100%" /><br />
      <b>AT32 Real-Time Co-Processor & Power Board</b><br />
      <sub>High-frequency servo bus polling, IMU sampling & 7–12 V DC power management</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.hiwonder.com/products/hx-08lcm"><img src="./docs/media/hw-servos.jpg" alt="HX-08LCM Coreless Magnetic Encoder Bus Servo" width="100%" /></a><br />
      <b><a href="https://www.hiwonder.com/products/hx-08lcm">HX-08LCM Coreless Bus Servos</a></b><br />
      <sub>Magnetic encoder · 8 kg·cm torque · 0.06 s/60° · stainless steel gears</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/hw-frame.jpg" alt="RDK-Dino Dual-Axis Aluminum Alloy Frame" width="100%" /><br />
      <b>Dual-Axis Aluminum Alloy Frame</b><br />
      <sub>Dual-bearing hip/leg mounts & anodized brackets for minimal backlash</sub>
    </td>
  </tr>
</table>

<div align="center">
  <img src="./docs/media/unboxing-rdk-dino.jpg" alt="Unboxing RDK-Dino" width="88%" />
  <p><em><b>Pre-Assembled Out of the Box:</b> Factory-calibrated RDK-Dino with pre-installed RL policies — power on, join Wi-Fi, and start controlling in minutes.</em></p>
</div>

### Technical Specifications

| Specification | Detail |
| :--- | :--- |
| **Product Name** | Hiwonder RDK-Dino Open-Source Bipedal Robot Dinosaur |
| **Structure** | Dual-axis hard aluminum alloy load-bearing frame + modular 3D-printed dinosaur shells (Black & Orange) |
| **Degrees of Freedom** | `15 DOF` (5 per bipedal leg + 4 head/neck + 1 jaw/mouth) |
| **Actuators** | 15× [`HX-08LCM`](https://www.hiwonder.com/products/hx-08lcm) coreless magnetic-encoder serial bus servos (`8 kg·cm`, `0.06 s/60°`, stainless steel gears, `1 Mbps` UART) |
| **Main Controller** | **D-Robotics RDK X5 Module (Sunrise 5)** — 8-core ARM Cortex-A55, `10 TOPS BPU`, Ubuntu 22.04 LTS (`aarch64`) |
| **Co-Processor** | `AT32` real-time MCU (bus ID `200`) for deterministic servo bus I/O & sensor sync |
| **Sensors & Audio** | `8 MP` wide-angle MIPI CSI camera (`IMX219`, `960p30` 4:3 H.264 WebRTC), `QMI8658` 6-axis IMU, `VL53L0X` (`TOF200C`, up to `2 m`), `TLV320AIC3104` codec with mic & speaker |
| **Built-In RL Policies** | `50 Hz` ONNX Runtime: `walk`, `stand`, `sitstand`, `ground_pick`, `kick_left`, `kick_right` (supports online model updates) |
| **Connectivity & Software** | Wi-Fi (AP/STA), BLE, Bluetooth PS3 gamepad, WebRTC; **RDK-Dino Studio** (`:8090`), `rdk-dino_rl` |

---

## Repository Architecture

This Rust workspace contains the robot's onboard services, hardware drivers, and development CLIs:

| Crate / Directory | Purpose |
| :--- | :--- |
| `robotd/`, `dino-control/` | Core robot control daemon, `50 Hz` ONNX policy inference loop, HX servo bus & IMU sensing |
| `robotd-params/`, `kinematics/`, `odometry/` | Startup parameter validation, forward kinematics definitions & odometry estimation |
| `mediad/`, `uyvy/`, `dino-detect/`, `pet-detect/` | RDK X5 MIPI IMX219 hardware H.264 WebRTC pipeline, frame capture & edge vision detection |
| `btd/`, `dino-ble/`, `padd/`, `pad-imu/` | Bluetooth Low Energy GATT JSON-RPC transport & PS3/wireless gamepad input mapping |
| `configd/`, `tof/`, `sounds/`, `dino-ipc-proto/` | Wi-Fi & device identity service, `VL53L0X` ToF ranging (`tofd`), audio prompts & IPC contracts |
| `updater/`, `robotctl/`, `dinoctl/` | Rollback-safe signed OTA updater (`updaterd`) & local / BLE CLI tools |
| `extensions/rdk-dino_studio/` | Git submodule hosting [RDK-Dino Studio](https://github.com/Hiwonder/rdk-dino_studio) (`:8090` web console & `webpadd`) |
| `deploy/`, `scripts/`, `assets/` | Systemd units, `robotd.toml`, X5 media/network scripts & dinosaur prompt/network audio assets |

---

## Update, Build & Deployment Guides

Detailed OTA update workflows, computer cross-compilation commands (`cargo-zigbuild`), RDK X5 deployment, PS3 gamepad setup, and serial troubleshooting live in the dedicated developer guide:

| Guide | Description | Link |
| :--- | :--- | :--- |
| **OTA Update & Recovery** | Upgrade via Studio (`0.2.0+` Online / Offline update) or terminal `update.py` | [Update and deployment](docs/update-and-deployment.md#update-and-deployment) |
| **Cross-Compile on Computer** | Cross-build ARM64 Rust binaries & Studio frontend on x86-64 Ubuntu / WSL 2 and sync to RDK X5 | [Cross-compile on a computer](docs/update-and-deployment.md#cross-compile-on-a-computer) |
| **X5 Runtime & Video Notes** | RDK X5 runtime deployment details & MIPI IMX219 hardware H.264 WebRTC architecture | [X5 Runtime Deployment](docs/x5-runtime-deployment.md) · [X5 Studio Video](docs/x5-studio-video.md) |
| **Serial / Bus Troubleshooting** | Diagnose and recover from device status read failures | [Recover from a status read failure](docs/update-and-deployment.md#recover-from-a-device-status-read-failure) |

---

## Mirrors & Community

- **GitHub**: https://github.com/Hiwonder/rdk-dino
- **Gitee (China Mirror)**: https://gitee.com/hiwonder_official/rdk-dino
- **Community Forum**: https://forum.hiwonder.com/

---

## License

- Core runtime source code in this repository is licensed under the [Apache-2.0 License](LICENSE).
- Submodule `extensions/rdk-dino_studio` is licensed under [AGPL-3.0](https://github.com/Hiwonder/rdk-dino_studio/blob/main/LICENSE).
- RDK-Dino 3D models and meshes in [rdk-dino_rl](https://github.com/Hiwonder/rdk-dino_rl/blob/main/LICENSE-RDKDINO-MODELS.md) and Studio's 3D viewer assets are licensed under **CC BY-NC-SA 4.0**.

## Acknowledgments

- [WonderDuck](https://github.com/Hiwonder/wonderduck)
- [MicroDuck](https://github.com/pollen-robotics/microduck)
- [MjLab](https://github.com/mujocolab/mjlab)
- [MuJoCo](https://github.com/google-deepmind/mujoco)
- [BAM](https://github.com/Rhoban/bam)
