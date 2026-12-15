# RDK X5 WonderDuck 部署变更记录

2026-11-20，在 D-Robotics X5 MD V0.2 上部署 WonderDuck。板端系统为 RDK OS 3.5.0、Ubuntu 22.04.5 LTS（ARM64）。参考系统为挂载在 `/mnt/mmc` 的 RK3566 WonderDuck 文件系统（`/dev/mmcblk1p3`，ext4）。本机采用参考机的源码目录部署方式，运行目录为 `/home/sunrise/wonderduck`。预设、音效、ONNX Runtime 和模型取自参考系统，控制程序使用本机 X5 构建产物。

**验收结束时，`robotd.service` 已停止，开机启动暂缓。** 左髋侧摆舵机（ID 21）曾升至 90°C，停机后实测温度降到 64°C，扭矩使能寄存器仍为 `1`。提示音和 Studio 配网服务均在运行，已设为开机启动。

## 账号、权限与运行文件

| 文件或目录 | 本次配置 |
| --- | --- |
| `/etc/group` | 将 `sunrise` 加入 `input`（GID 105）。`sunrise` 通过已有的 `robot`（GID 990）和 `dialout` 组访问主控 socket 和 HX 串口。 |
| `/etc/sudoers.d/010_sunrise-nopasswd` | 将既有文件权限由 `0755` 调整为 `0440`，属主为 `root:root`。 |
| `/etc/udev/rules.d/99-gamepad-pairing.rules` | 安装参考系统的 PS3 手柄识别规则，重新加载 udev 规则。 |
| `/home/sunrise/wonderduck/target/release/` | 直接使用本机的 `robotd`、`padd`、`webpadd`、`tof-distance-service` 和 `robotctl`。`/usr/local/bin/robotctl` 链接到当前构建目录。 |
| `/home/sunrise/wonderduck/extensions/wonderduck_studio/console/` | 从源码目录运行 Studio，服务身份为 `sunrise`，生产前端位于 `web/build/`。`servo-layout.json` 取自参考机，包含 15 个 HX 舵机。`actions/`、`action-groups/` 和 `calibrations/` 供 Studio 写入。 |
| `/home/sunrise/wonderduck/policies/`、`model-defaults/` 和 `model-current/` | 存放参考机的基础、默认和活动模型。`/etc/robot/robotd.models.json` 将六个活动模型的路径改为本机源码目录，保留参考机的 SHA-256。实际加载的行走模型为 `model-current/` 中的 `velocity.onnx`。 |
| `/home/sunrise/wonderduck/onnxruntime-linux-aarch64-1.28.0/` | 按参考机的源码目录布局保存 ONNX Runtime 发行包。 |
| `/var/lib/robot/sounds/` 和 `/var/lib/robot/audio-clips/` | 安装 82 个合成音效及 `duck1.wav`、`duck2.wav`、`dinosaur1.wav`、`dinosaur2.wav`。 |

## 主控与外设配置

- `/etc/robot/robotd.toml` 使用 HX `/dev/ttyS1`、50 Hz 控制和六个策略（站立、拾取、起坐、行走及左右踢球）。拾取周期为 4 秒，结束相位为 `1.0`，动作缩放按参考机设置为 `1.0`，启用 `limp_fall`，关闭待机动作。手柄 `A/B/X/Y/LB/RB` 对应 `sit_toggle/ground_pick/roulade/headstand/kick_left/kick_right`。
- `/etc/robot/` 补齐 `robotd.head-tracking.json`、`robotd.coordinated-pid.json`、`robotd.mouth-sound.json` 和 `robotd.color-presets.json`，四份文件及主配置均为 `root:robot`、`0644`。
- 音频输出使用 `plughw:aic3104,0`。`scripts/audio-output.py` 保留播放锁与预热，`scripts/audio_speaker.py` 检测到 X5 的功放设备树节点时交由 ASoC 驱动控制。提示音服务从 `target/prompt-sounds/` 读取开机和低电量 WAV，从 `assets/prompt-sounds/network/` 读取网络播报素材。
- ToF 启动参数指定 `--tof-bus 3`，VL53L0X 的预期地址为 `0x29`。X5 相机启动器直接执行仓库中的 `target/release/mediad`，从 `~/.local/share/wonderduck-dev/x5-media/` 加载媒体插件和依赖库。

## systemd 与配网

新 X5 装板时，在源码根目录运行 `sudo sh scripts/setup-x5-mdns.sh`，为 Studio 的 WebRTC 预览启用 Wi-Fi mDNS 解析。配置按无线网卡类型匹配，连接可以跨 SSID 继承。[安装、制作镜像与验收](x5-studio-video.md#wi-fi-mdns-与换板部署)

| 配置文件 | 生效内容 |
| --- | --- |
| `/etc/systemd/system/robotd.service` | 主单元指向 `/home/sunrise/wonderduck/target/release/robotd`，以 `root:robot` 运行，通过 `/run/robotd.sock`（`0660`）提供 IPC。启动前检查包含 X5 外设和策略参数的 `source.conf` 是否存在。 |
| `/etc/systemd/system/robotd.service.d/source.conf` | 提供 X5 的完整启动命令和 ONNX Runtime 路径，应用参考机的速度上限和退出时序。`NoNewPrivileges=no` 支持 Studio 的既有 sudo 流程。相机 SDK 可写 `/sys/class/gpio` 和 `/sys/devices/platform/soc/34000000.a55_apb0/34130000.gpio`，其余 sysfs 受 `ProtectKernelTunables=yes` 保护。Web 手柄录音路径为 `/var/lib/webpadd/records/audio/system-test`。[X5 覆盖配置模板](../deploy/systemd/robotd.service.d/x5-source.conf) |
| `/etc/tmpfiles.d/wonderduck-x5-media.conf` | 创建 `sunrise:robot`、`0770` 的 `/run/wonderduck-x5-media/` 及 `root:robot`、`0644` 的 `/run/lock/audio-output.lock`。 |
| `/etc/systemd/system/wonderduck-prompt-sounds.service` | 执行 `/home/sunrise/wonderduck/scripts/prompt-sounds.py`。 |
| `/etc/systemd/system/wifi-manager.service` 和 `/opt/robot/wifi-manager/` | 复用参考系统的配网协议，经 NetworkManager 响应 Studio 的连接和热点请求。仅监听 `127.0.0.1` 的 TCP `9026`、`9028`，日常重连由 NetworkManager 负责。热点密码在本机生成并存入 `/etc/wifi-manager/hotspot.psk`（`root:root`、`0600`）。 |

## 验证结果

| 验证项 | 结果 |
| --- | --- |
| 配置、权限和构建 | `systemd-analyze verify` 与 `visudo -c` 通过。`id sunrise` 确认 `input` 和 `robot` 组权限。`cargo build --release --locked --offline -j1 -p robotctl` 通过，`robotctl --version` 输出 `0.1.0`。 |
| 主控和 IMU | 源码部署使用 `--fake --motion-only` 运行约 50 Hz，六个活动模型的路径和摘要均匹配。先前真机日志确认 15 个关节在线，`robotctl health` 报告 ID200 IMU 就绪、总线读超时为 0。ID200 持久标定只读回查为 `flags=0x7`、`generation=2`。 |
| Studio 和媒体 | 源码版 Studio 在回环地址的 HTTPS `9443` 首页与 `web/build/index.html` 一致。先前的媒体测试源通过本地帧 socket 返回 `256 × 144` UYVY 帧（73728 字节）。 |
| 提示音与网络 | AIC3104 静音播放测试通过，提示音服务生成启动标记。模拟后端验证了 Studio 的连接和热点协议，服务启用前后的 `wlan0` 连接配置 UUID 一致。实际切网和热点切换待现场验收。 |

## 现场待查

- **左髋侧摆舵机（ID 21）**。日志记录 `robot.init: torque on, holding current pose`，请求来源待查。普通 `systemctl stop robotd` 使用 `SIGTERM`，本次停机后扭矩仍开启。请在现场稳固支撑机身、避开关节，再切断舵机供电。排除过热和扭矩保留问题后再恢复主控。
- **IMX219**。GPIO 权限调整后，SDK 可读到芯片 ID，初始化写入仍返回 `-207`（`HB_CAM_I2C_WRITE_FAIL`）。独立采集脚本复现同一错误，优先检查 CSI 排线和模组供电。[X5 图传记录](x5-studio-video.md)
- **VL53L0X**。`/dev/i2c-3` 的 `0x29` 地址无应答，独立寄存器读取返回 `Remote I/O error`。检查扩展板 J2 接线和模组供电。[X5 测距记录](tof-distance-service.md)

## 备份与相关记录

`/var/backups/wonderduck-robotd-unit.W7W8SZwd/` 保存更新主单元前的 `robotd.service` 和 `source.conf`。`/var/backups/wonderduck-source.K6ZNm9e9/` 保存切换源码部署前的主控配置、systemd 单元和 `robotctl` 链接。原 `/opt/robot/daemon/` 整体归档在该备份目录的 `daemon/` 下。初次配置前的 `robotd.toml`、`group` 和 sudoers 文件保存在 `/var/backups/wonderduck-x5.cdnmI99Z/`。

此前的开发环境配置和主机端标定文件拷贝另有记录。[开发环境](system-changes.md) · [IMU 标定文件](imu-calibration-copy.md)
