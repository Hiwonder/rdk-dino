# RDK X5 上的 Studio 图传

## 目标与验收

沿用 Studio 现有的 WebRTC 信令。HTTP 页面连接媒体端口 8443，HTTPS 入口 9445 转发到本机 8443。浏览器收到视频轨并持续解码后才算播放成功。

1. **准备运行时。** 使用 `~/.local/share/wonderduck-dev/env.sh` 提供的 GStreamer 1.22.12 和 Rust 工具链构建 `mediad`。验证插件能创建 `webrtcsink`、`webrtcbin`，并成功协商 H.264。
2. **单独验证 WebRTC。** 复制一份临时配置，设置 `[media] source = "test"`，以普通用户启动 `mediad`。其内置测试源为 256×144、5 fps。验证生产者注册、视频播放和刷新重连。
3. **接入 IMX219。** X5 启动器向 `mediad` 传入 `--camera-device x5-imx219`，从机器人参数读取 `[media].quality`。`x5imx219src` 通过 `sp_open_camera_v2` 打开一次 1920×1080@30 中心裁剪模式，VSE 按档位输出 NV12。WebRTC、本地取帧和检测共享这一路画面。
4. **集成启动和恢复。** X5 专用 `camera-launch` 提供 `--check`，持有互斥锁并管理 `mediad`。`webpadd-media.sock` 向 `robotd` 的健康检查提供 UYVY 帧。

独立测试使用普通用户、回环监听和隔离的机器人控制套接字。正式切换 `robotd` 时先让机器人进入休息状态。

## 在 X5 上运行

在源码根目录以 `sunrise` 执行。准备脚本使用 `~/.local/share/wonderduck-dev/env.sh`，将 Jammy 插件和针对 GStreamer 1.22.12 构建的 `webrtcsink` 0.14.5 安装到 `~/.local/share/wonderduck-dev/x5-media/`，并在仓库中构建 `target/release/mediad`。采集插件链接板载 `libspcdev`。首次在板端构建需要联网和数 GiB 空闲磁盘。

```bash
bash scripts/prepare-x5-media.sh
source "$HOME/.local/share/wonderduck-dev/env.sh"
cargo build --locked -j1 -p robotd
```

相机空闲时可单独检查采集、测试画面和真机画面。以下两条启动命令均在前台运行，一次选择一种，按 Ctrl+C 释放端口和摄像头。

```bash
# 旧 Python 采集原型仅用于独立对照，运行前应先释放相机。
/usr/bin/python3 scripts/x5_camera_frames.py --probe 60
scripts/x5_camera_launch.py --test
# 结束测试源后，在可信局域网向 Studio 提供真机画面
scripts/x5_camera_launch.py --host 0.0.0.0
```

打开现有的 Studio 页面查看摄像头小窗。独立启动器默认监听回环地址。`--host 0.0.0.0` 允许局域网直接访问信令端口 `8443` 和媒体控制台 `18080`。图传没有鉴权，媒体进程使用 `--no-remote`，其控制通道与真实机器人控制套接字隔离。

运行时优先使用 `x5h264enc`，由 `/dev/vpu` 编码 WebRTC 视频及按需开启的 H.264 帧流。建立 WebRTC 会话时，日志会显示 `encoder=x5h264enc`。硬编要求宽高都按 8 对齐，至少为 256×128。插件缺失、设备权限不足或输入规格不支持时走软件编码。遇到 VPU 驱动错误或资源不足，可在启动前设置 `GST_PLUGIN_FEATURE_RANK=x5h264enc:0`，让两条支路都停用 X5 硬编。

源码布局中的 `target/debug/robotd` 和 `target/release/robotd` 会根据设备树选择 `scripts/x5_camera_launch.py`。启动器按仓库路径直接执行 `target/release/mediad`。只更新 `mediad` 时，加载上述构建环境后运行 `cargo build --locked --release -j1 -p mediad`，下次启动媒体进程即使用新产物。root 启动的监督器通过系统 `setpriv` 切换到 `sunrise`，保留读取摄像头所需的附加组。独立运行 `scripts/x5_camera_launch.py` 可搭配已有 Studio 验证画面。

X5 与 RK3566 使用同一组档位。默认 `720p30` 的 WebRTC、本地 PNG 和 Unix UYVY 均为 1280×720，Unix 每帧 1,843,200 字节。WebRTC 的默认起始码率为 2 Mb/s。

| `[media].quality` | VSE 输出 | WebRTC / `/frame` / `media.frame` | 按需 H.264 |
| --- | --- | --- | --- |
| `1080p30` | 1920×1080 @ 30 | 1920×1080 @ 30 | 640×360 @ 5 |
| `720p30`（默认） | 1280×720 @ 30 | 1280×720 @ 30 | 640×360 @ 5 |
| `720p15` | 1280×720 @ 30 | 1280×720 @ 15 | 640×360 @ 5 |
| `360p30` | 640×360 @ 30 | 640×360 @ 30 | 640×360 @ 5 |

表中的尺寸对应未旋转画面，帧率为目标值。取帧接口按请求提供一张新图。`720p15` 在 VSE 后丢帧，沿用同一传感器视场。按需 JPEG 默认把长边限制为 640 像素，可由调用方设置上限。

## 目标追踪和行人跟随的相机内参

两种追踪都用相机内参把检测框的位置换算成运动方向。预览能播放、识别框也能更新时，如果 WebRTC 控制通道的 `media.video` 只返回 `width`、`height` 和 `rotate` 等字段，缺少 `intrinsics` 就会触发 `paused_vision`。

默认沿用原版 X5 的 Alpha 模组内参。`mediad` 将其等比换算到当前档位的 WebRTC 尺寸，随 `media.video` 发布内参、畸变系数和 `intrinsics.source="family"`。已有本机中心裁剪实测标定时，在 `robotd` 实际使用的参数文件（默认 `/etc/robot/robotd.toml`）中填写 `[media.intrinsics]`。

`width` 和 `height` 是标定分辨率，`fx`、`fy`、`cx`、`cy` 的单位为像素。`distortion` 按 OpenCV 的 `k1, k2, p1, p2, k3` 排列，可在标定未建模畸变时留空。标定应来自当前镜头、同一传感器模式下未旋转的 640×360 画面或同一取景范围的等比例图像。下面的白场标定只校正颜色和亮度。

采集棋盘格时可让机器人保持静止，只移动标定板。在板端执行 `curl -fsS http://127.0.0.1:18080/frame -o "imx219-$(date +%s%N).png"` 可保存一张当前档位分辨率的本地帧。让完整的棋盘格覆盖中心、四角及不同倾角，采集约 15～20 张清晰图像，并记下棋盘的内角点列数、行数和格边长，供 OpenCV 标定使用。

填写了本机标定时，X5 启动器会将其写入运行时 `x5-camera.toml`，`mediad` 优先选用并发布 `intrinsics.source="robot"`。Ubuntu 22.04 的系统 Python 使用 `tomli` 读取 TOML。独立启动时可用 `scripts/x5_camera_launch.py --params <参数文件>`。重新打开媒体服务后可在 `mediad` 的 `camera geometry` 日志中核对来源和焦距。

## IMX219 1080p 白场标定

2026-11-21 在本机 X5 MD V0.2 上，用均匀照明的哑光白背景适配了 IMX219 的 1920×1080@30 模式。校正调整了七组光源 LSC 表中红、蓝通道的空间增益，保留了绿色通道和自动白平衡。使用相同镜头、模组和 ISP 版本的板子可复用此配置。更换镜头后应重新做白场对照。[ISP 标定文件](../deploy/camera/imx219-1080p-local.json) · [systemd 挂载单元](../deploy/systemd/usr-hobot-lib-sensor-imx219_1920x1080_tuning.json.mount)

在目标 X5 的项目根目录安装。`--check` 可由普通用户运行，检查两个安装文件是否与项目一致、挂载是否指向该标定文件且为只读，以及单元是否处于运行和开机启用状态。[X5 装板入口](../scripts/setup_x5_board.sh)

```sh
sudo sh scripts/setup_x5_board.sh
sh scripts/setup_x5_board.sh --check
```

标定安装在 `/etc/robot/camera/imx219-1080p-local.json`，挂载单元安装在 `/etc/systemd/system/`。单元将标定文件只读挂载到 SDK 固定读取的 `/usr/hobot/lib/sensor/imx219_1920x1080_tuning.json`。首次安装会核对厂商原始 IQ 的 SHA-256。已有不同的本机配置时，脚本会报告冲突路径，供操作者核对。相机在下次打开时加载标定。

| SHA-256 校验对象 | 摘要 |
| --- | --- |
| 厂商原始 1080p IQ | `4523d2121340335664b83cbfcb5ba3b808d2b5355681bfd588f89f08cbaccd8d` |
| 本机镜头校正后的 IQ | `75991f028359ba80b03bddbf90ba5043f4ed852467c827f56100056e78192668` |

从正式配置重开相机后，在同一白背景下采样 12 帧。中心分区的 R/G 从 0.85 变为 1.00，右上角从 1.18 变为 0.99。按 11×17 个分区计算，R/G 的第 95 与第 5 百分位之差从 0.371 缩小到 0.019，B/G 从 0.211 缩小到 0.032。这组实测覆盖本机镜头和采样时的光源。

要恢复厂商 IQ，在板上执行以下命令，再重新打开相机。校正配置保存在 `/etc/robot/camera/`，可通过装板脚本再次启用。

```sh
sudo systemctl disable --now usr-hobot-lib-sensor-imx219_1920x1080_tuning.json.mount
```

## Wi-Fi mDNS 与换板部署

X5 的 `webrtcbin` 在处理浏览器的 `.local` 候选时并行查询 IPv4（A）和 IPv6（AAAA），每个地址族一有结果就交给 ICE。带数字 IP 的候选直接参与连通性检查。浏览器可以保留默认隐私设置。直连需要至少一条双方可达的路径。

`bash scripts/prepare-x5-media.sh` 会从校验过的 Jammy 1.20.3 源码构建插件，安装到 `~/.local/share/wonderduck-dev/x5-media/plugins/libgstwebrtc.so`。下次启动 `mediad` 时加载。排查首帧时可在启动媒体进程前设置 `GST_DEBUG=webrtcbin:4` 和 `RUST_LOG=info`，按同一会话对照 `X5 mDNS A`、`X5 mDNS AAAA` 和 `ICE connection state` 的时间。查询在会话关闭时取消。

Studio 浏览器可能用临时的 `.local` 名称提供 WebRTC 候选地址。对于使用 NetworkManager 和 `systemd-resolved` 的 X5，在新板的源码根目录运行一次以下命令。脚本安装配置，短暂重启 DNS 解析服务，然后在线重载 NetworkManager。[安装脚本](../scripts/setup-x5-mdns.sh)

```bash
sudo sh scripts/setup-x5-mdns.sh
```

| 仓库模板 | 安装位置与作用 |
| --- | --- |
| [systemd-resolved 模板](../deploy/systemd/resolved.conf.d/90-wonderduck-mdns.conf) | `/etc/systemd/resolved.conf.d/90-wonderduck-mdns.conf` 设置 `MulticastDNS=resolve`，允许查询局域网名称。 |
| [NetworkManager 模板](../deploy/NetworkManager/conf.d/90-wonderduck-mdns.conf) | `/etc/NetworkManager/conf.d/90-wonderduck-mdns.conf` 按 `type:wifi` 匹配无线网卡，为使用默认值的连接设置 `connection.mdns=1`（仅解析）。换网卡名或 SSID 后仍可继承。 |

制作 X5 镜像时，将两份模板安装到镜像内相同的 `/etc` 路径，权限为 `root:root`、`0644`。首次启动并连上 Wi-Fi 后，用以下命令验收。`resolvectl mdns` 的 `Global` 和实际无线接口应均显示 `resolve`。连接配置中的 `connection.mdns=-1` 表示继承默认值，显式设置优先于模板。脚本为已激活且使用默认或仅解析策略的 Wi-Fi 同步当前链路设置。新连接在激活时由 NetworkManager 应用策略。最后从同一局域网打开 Studio，确认摄像头画面持续更新。

```bash
nmcli -f DEVICE,TYPE,STATE,CONNECTION device status
resolvectl mdns
```

回退时，将两份 `/etc` 文件移出各自的 `conf.d` 目录。安装前若已有同名且内容不同的配置，从安装脚本留下的编号备份恢复原文件。随后运行 `sudo systemctl restart systemd-resolved` 和 `sudo systemctl reload NetworkManager`。

### 2026-11-21 装板脚本核查

通用的 Radxa 装板脚本和 X5 媒体启动器沿用系统的 mDNS 策略。X5 的 Wi-Fi 解析策略由上述装板步骤安装。

- `scripts/provision.sh` 在第一阶段依次运行 `setup-board.sh` 和 `migrate-network.sh`。前者面向 Radxa Zero 3W / Armbian，其 `check_network()` 检查 `nmcli`、`wlan0` 的管理状态和迁移回退服务。后者的 `configure_nm_dns()` 按 `systemd-resolved` 是否运行选择 `dns=systemd-resolved` 或 `dns=none`，沿用系统已有的 mDNS 策略。[装板入口](../scripts/provision.sh) · [网络检查](../scripts/setup-board.sh) · [DNS 后端选择](../scripts/migrate-network.sh)
- X5 的媒体准备和启动脚本沿用板上的名称解析服务。Studio 生成 HTTPS 证书时将 `<hostname>.local` 列入证书可用的名称，这一步只影响证书校验。[X5 媒体准备](../scripts/prepare-x5-media.sh) · [X5 启动器](../scripts/x5_camera_launch.py) · [Studio 证书生成](../extensions/wonderduck_studio/console/app/system/secure_transport.py)

本次 X5 排查时，`wlan0` 最初显示 `-mDNS`。临时配置 `/run/systemd/resolved.conf.d/90-wonderduck-rtc-test.conf` 在 `[Resolve]` 下设置了 `MulticastDNS=resolve`。重启 `systemd-resolved` 后，通过 `resolvectl mdns wlan0 resolve` 为 Wi‑Fi 启用仅解析模式。随后 Studio 重连并恢复画面。该文件随重启清除，当时使用的 NetworkManager 连接配置仍为 `connection.mdns=-1`（继承默认值）。

持久化后，本板 `/etc` 下的两份文件与仓库模板逐字节一致。停用 `/run` 的测试配置并运行安装脚本后，`resolvectl mdns wlan0` 返回 `resolve`，`wlan0` 保持连接，媒体服务连续返回了两张内容不同的 640×360 图像。本次为在线验证，冷启动和第二块 X5 的验收待实测。

可用以下只读命令区分当前生效值与连接配置中保存的值。

```bash
systemd-analyze cat-config systemd/resolved.conf
resolvectl mdns wlan0
nmcli -g connection.mdns connection show "$(nmcli -g GENERAL.CONNECTION device show wlan0)"
```

## Studio 物体检测（YOLO26）

在 X5 上打开 Studio 物体检测时，`webpadd` 会启动板载 BPU，从 `mediad` 读取 UYVY 帧。使用官方 YOLO26s Detect 的 640×640 NV12 权重，输出 COCO 80 类检测结果。`/objects` 返回的检测框以旋转后的直立画面为坐标系。[D-Robotics X5 模型样例](https://github.com/D-Robotics/rdk_model_zoo/tree/4f378d74fcf3507ba1336a14f5bf66bfecab2990/samples/vision/ultralytics_yolo26)

首次部署或更新检测代码时，在仓库根目录执行以下命令。下载脚本校验 SHA-256，已有正确的权重可以离线复用。推理依赖 X5 系统 Python 中的 `hobot_dnn.pyeasy_dnn`、NumPy 和 OpenCV。

```bash
scripts/prepare-x5-yolo26.sh
/usr/bin/python3 -I -c 'from hobot_dnn import pyeasy_dnn; import cv2, numpy'
source "$HOME/.local/share/wonderduck-dev/env.sh"
scripts/build-robotd-webpadd.sh
```

程序先查找仓库 `models/yolo26s_detect_bayese_640x640_nv12.bin`，也支持系统目录 `/opt/hobot/model/x5/basic/` 下的同名文件。要使用其他位置的同格式权重，在启动 `webpadd` 的环境中设置 `WONDERDUCK_YOLO26_MODEL` 为绝对路径，该设置优先于自动查找。

在下次正常启动后打开检测，`webpadd` 日志会显示 `object detector started`、`backend="bpu"` 和实际模型路径。若 X5 日志仍显示 `models/object-detection.rknn`，检查 `webpadd` 启动日志中的 `exe` 是否指向刚构建的 `target/release/webpadd`。若显示 `camera frames unavailable`，检查 `mediad` 和相机连接。

## Python 采集原型的板端验收记录

| 检查项 | 实测结果 |
|---|---|
| 媒体环境 | `gst-inspect-1.0` 成功加载 `webrtcsink`、`webrtcbin`、ICE 和 x264。`gst-launch-1.0` 完成 5 帧测试图的 H.264 编码。 |
| 内置测试源 | `mediad` 在 `8443` 注册生产者，`media.frame` 返回 256×144 UYVY 和完整的 73728 字节。Studio 预览组件收到 256×144 的 `video/H264`，浏览器解码计数达到 14 帧。 |
| IMX219 | CSI 0 读取 1920×1080 NV12，60 帧缩放和转换耗时 2.19 秒。经 `mediad` 连续取得带递增采集时间戳的 640×360 UYVY 帧，每帧 460800 字节。 |
| 浏览器播放及刷新 | 独立无头 Firefox 加载仓库中的 Studio 预览组件。刷新后 `getStats()` 报告 `video/H264`、640×360，`framesDecoded` 从 47 增至 254。测试使用 OpenH264，测试配置允许本机 ICE 地址。 |
| 自动恢复 | 使用 `target/debug/robotd --fake --no-policy --with-camera`，控制使用模拟 I/O，相机使用真实 IMX219。终止其采集子进程后，监督器重试，重新取得了完整的 460800 字节帧。中间几次 SDK 探测选到 640×480 或 1632×1232，恢复时间取决于传感器探测结果。 |

首次使用的 Firefox 若在 SDP 应答里返回 `m=video 0`，检查其 WebRTC H.264 解码能力。若已协商 H.264 但 ICE 一直停在 `connecting`，检查浏览器与板卡之间的候选地址可达性，特别是 `.local` 的解析。HTTPS 部署还需要 Studio 的 `9445 → 8443` 代理运行。本次浏览器数据来自本机组件测试，异机 HTTPS、色彩和端到端延迟仍待在目标网络下验收。
