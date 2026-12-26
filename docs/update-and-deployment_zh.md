# RDK-Dino 更新、编译与部署指南

[← 返回 README](../README_zh.md)

[English](update-and-deployment.md) | **简体中文**

---

## 更新与部署

以下更新方式均适用于已烧录并完成配置的 RDK-Dino（RDK X5）设备。进行在线更新前，请先在 Studio 的「网络管理 → 局域网模式」中将机器人连接到可访问互联网的可信 Wi-Fi 网络。

### Studio 0.2.0 及以上

在 Studio（`http://<设备IP>:8090`）打开「系统设置 → 软件版本 → 检查更新 / 在线更新」。确认版本后开始更新，页面将实时显示下载进度、安装状态，以及安装或启动失败后的自动回滚恢复结果。

当发布版本提供离线更新包（`rdk-dino-source.tar` 与 `rdk-dino-build.tar`）时，可将同一版本的两个文件下载至电脑，打开「系统设置 → 软件版本 → 离线更新」并导入两个文件即可开始更新；也可在设备终端直接运行：

```bash
python3 ~/rdk-dino/scripts/update.py --lang zh --offline /path/to/rdk-dino-source.tar /path/to/rdk-dino-build.tar
```

### 通过设备终端更新

先在 Studio 点击「休息」并等待完成，然后在设备终端执行以下命令：

```bash
python3 <(curl -fsSL --connect-timeout 10 https://gitee.com/hiwonder_official/rdk-dino/raw/main/scripts/update.py) --lang zh
```

选择 **2（Gitee）** 或 **1（GitHub）**。输入版本号，或直接回车安装最新正式版。

安装时会更新启动配置，并保留设备标定、模型与动作组。如果本地文件与新版本冲突，更新会自动停止并保留原文件，处理冲突后重新执行即可。

---

## 在电脑上交叉编译

推荐在 x86-64 Ubuntu 22.04 或 x86-64 WSL 2 Ubuntu 上进行交叉编译，避免在板端长时间编译 Rust 工程。在电脑上安装 Git、curl、rsync、pkg-config、带 `venv` 的 Python 3、C 编译器和 Node.js 20+（WSL 2 请在 Ubuntu Bash 终端操作，并将仓库克隆到 Linux 家目录）：

```bash
git clone --branch main --recurse-submodules https://gitee.com/hiwonder_official/rdk-dino.git
cd rdk-dino
```

安装 Rust、ARM64 目标、`cargo-zigbuild` 和 Zig：

```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal
. "$HOME/.cargo/env"
rustup toolchain install 1.99.0 --profile minimal
rustup target add aarch64-unknown-linux-gnu --toolchain 1.99.0
cargo +1.99.0 install cargo-zigbuild --version 0.23.4 --locked
build_env="$HOME/.local/share/rdk-dino-build"
python3 -m venv "$build_env"
"$build_env/bin/pip" install ziglang==0.14.1
ln -sf "$("$build_env/bin/python" -c 'import pathlib, ziglang; print(pathlib.Path(ziglang.__file__).parent / "zig")')" "$build_env/bin/zig"
export PATH="$build_env/bin:$PATH" CARGO_ZIGBUILD_PYTHON_PATH="$build_env/bin/python"
```

将示例 IP 改为设备 IP，复制设备上的 ARM64 `libudev`，然后编译程序与 Studio 网页前端：

```bash
robot=sunrise@192.168.149.1
sysroot="$HOME/.local/share/rdk-dino-sysroot"
mkdir -p "$sysroot/lib/aarch64-linux-gnu" "$sysroot/usr/lib/aarch64-linux-gnu/pkgconfig"
scp "${robot}:/lib/aarch64-linux-gnu/libudev.so.1" "$sysroot/lib/aarch64-linux-gnu/libudev.so"
cat > "$sysroot/usr/lib/aarch64-linux-gnu/pkgconfig/libudev.pc" <<'EOF'
prefix=/usr
libdir=/lib/aarch64-linux-gnu
includedir=/usr/include
Name: libudev
Description: Library to access udev device information
Version: 249
Libs: -L${libdir} -ludev
Cflags: -I${includedir}
EOF
export PKG_CONFIG_SYSROOT_DIR="$sysroot"
export PKG_CONFIG_LIBDIR="$sysroot/usr/lib/aarch64-linux-gnu/pkgconfig"
export PKG_CONFIG_ALLOW_CROSS=1
export DUCK_REVISION="$(git rev-parse HEAD)"
cargo +1.99.0 zigbuild --release --target aarch64-unknown-linux-gnu.2.35 -p robotd -p padd -p robotctl -p tof --bins --locked
cargo +1.99.0 zigbuild --release --target aarch64-unknown-linux-gnu.2.35 --manifest-path extensions/rdk-dino_studio/webpadd/Cargo.toml --bin webpadd --locked
npm ci --prefix extensions/rdk-dino_studio/console/web
npm run build --prefix extensions/rdk-dino_studio/console/web
```

部署本机编译结果前，先在 Studio 点击「休息」并等待完成，再在编译终端执行以下命令。源码同步仅包含 Git 已跟踪的文件，部署会保留设备上的模型、动作组、标定与 `/etc/robot`：

```bash
(
set -euo pipefail
test -s extensions/rdk-dino_studio/console/web/build/index.html
test -s extensions/rdk-dino_studio/console/web/build/debug.html
ssh "$robot" 'sudo systemctl stop robotd'
git ls-files scripts/ assets/prompt-sounds/network/ | rsync -a --files-from=- ./ "${robot}:/home/sunrise/rdk-dino/"
git -C extensions/rdk-dino_studio ls-files console/ webpadd/web/ | rsync -a --files-from=- extensions/rdk-dino_studio/ "${robot}:/home/sunrise/rdk-dino/extensions/rdk-dino_studio/"
rsync -a extensions/rdk-dino_studio/console/web/build/ "${robot}:/home/sunrise/rdk-dino/extensions/rdk-dino_studio/console/web/build/"
scp target/aarch64-unknown-linux-gnu/release/{robotd,padd,robotctl,tofd} extensions/rdk-dino_studio/webpadd/target/aarch64-unknown-linux-gnu/release/webpadd "${robot}:/home/sunrise/rdk-dino/target/release/"
scp assets/prompt-sounds/*.wav "${robot}:/home/sunrise/rdk-dino/target/prompt-sounds/"
ssh "$robot" 'sudo systemctl restart rdkdino-prompt-sounds && sudo systemctl start robotd'
)
```

如果部署失败，机器人服务可能保持停止，请排除错误后重新部署。

单独构建和验证前端的步骤请参阅：[从源码构建 Studio 完整前端](usage/studio-frontend-build.md)。RDK X5 媒体管线与图传说明请参阅：[X5 图传文档](x5-studio-video.md)。

---

## RDK X5 的 PS3 手柄连接

1. 在 Studio 的「网络管理」中查看设备蓝牙 MAC 地址。
2. 使用手柄配置工具将该地址写入 PS3 手柄。
3. 按下 PS 键，等待手柄连接。

在 Ubuntu 22.04 / BlueZ `5.64` 上，旧款 PS3 手柄可能短暂显示 `Connected: yes`，但在 PIN 认证阶段断开，且未生成 `/dev/input/js*`。系统在 `/etc/bluetooth/input.conf` 的 `[General]` 下保留 `ClassicBondedOnly=false`，重启蓝牙后生效（参见 [Ubuntu BlueZ 问题记录](https://bugs.launchpad.net/bluez/+bug/2045931)）。

按 PS 键后，可在板端验证蓝牙输入设备：

```bash
bluetoothctl devices
bluetoothctl info <手柄地址>
udevadm info -q property -n /dev/input/js0 | grep '^ID_BUS=bluetooth$'
sudo jstest --event /dev/input/js0
```

如需恢复默认认证，可将 `/etc/bluetooth/input.conf` 中该行改回 `#ClassicBondedOnly=true`，再执行 `sudo systemctl restart bluetooth.service`。

---

## 恢复状态读取故障

设备状态读取发生串口故障时，机器人会自动关闭运动控制，尝试恢复通信并逐个确认舵机卸力。如果故障持续，请检查舵机总线、AT32 协处理器接线及供电，再重新打开设备状态页；仍无法恢复时请联系技术支持。
