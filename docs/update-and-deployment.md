# RDK-Dino Update, Build & Deployment Guide

[← Back to README](../README.md)

**English** | [简体中文](update-and-deployment_zh.md)

---

## Update and deployment

Both update methods require a device with the RDK-Dino X5 system image installed and configured. Before an online update, open **Network → Wi-Fi network** in Studio and connect the robot to a trusted Wi-Fi network with internet access.

### Studio 0.2.0 and later

In Studio (`http://<DEVICE_IP>:8090`), open **Settings → Software version → Online update** (or **Check for updates**). Confirm the version to start the update. Studio shows download progress, installation status, and automatic recovery if installation or startup fails.

When a release provides offline packages (`rdk-dino-source.tar` and `rdk-dino-build.tar`), download both files for the same version to your computer, open **Settings → Software version → Offline update**, load both files, and select **Start update**.

You can also run offline update from a device terminal:

```bash
python3 ~/rdk-dino/scripts/update.py --lang en --offline /path/to/rdk-dino-source.tar /path/to/rdk-dino-build.tar
```

### Terminal update

Select **Rest** in Studio and wait for it to finish, then run the following command in the device terminal:

```bash
python3 <(curl -fsSL --connect-timeout 10 https://raw.githubusercontent.com/Hiwonder/rdk-dino/main/scripts/update.py) --lang en
```

Select **1 (GitHub)** or **2 (Gitee)**. Enter a version or press Enter for the latest stable release.

Installation updates the startup configuration and preserves device calibration, models, and action groups. If a local file conflicts with the new version, the update stops and keeps the original file. Resolve the conflict and run the command again.

---

## Cross-compile on a computer

We recommend cross-compiling on an x86-64 Ubuntu 22.04 computer (or x86-64 WSL 2 Ubuntu) rather than compiling heavy Rust targets directly on the robot. Install Git, curl, rsync, pkg-config, Python 3 with `venv`, a C compiler, and Node.js 20+, then clone the repository:

```bash
git clone --branch main --recurse-submodules https://github.com/Hiwonder/rdk-dino.git
cd rdk-dino
```

Install Rust, the ARM64 target, `cargo-zigbuild`, and Zig:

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

Replace the example IP with your RDK-Dino's IP. Copy its ARM64 `libudev` for linking and build the programs and Studio web frontend:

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

To deploy the local build, select **Rest** in Studio and wait for it to finish, then run:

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

Source synchronization copies only files tracked by Git. Deployment replaces program files while preserving device models, action groups, calibration, and `/etc/robot`.

For standalone Studio frontend build steps, see [Building Studio Frontend from Source](usage/studio-frontend-build.md). For RDK X5 media pipeline details, see [X5 Studio Video](x5-studio-video.md).

---

## PS3 Gamepad Pairing on RDK X5

1. Open **Network** in RDK-Dino Studio to view the robot's Bluetooth MAC address.
2. Write that Bluetooth MAC address to your PS3 controller using a Sixaxis/gamepad pairing tool.
3. Press the **PS** button and wait for the controller to connect.

On Ubuntu 22.04 / BlueZ `5.64`, legacy PS3 controllers may briefly report `Connected: yes` and then disconnect during PIN authentication without creating `/dev/input/js*`. The RDK-Dino image keeps `ClassicBondedOnly=false` under `[General]` in `/etc/bluetooth/input.conf` (see [Ubuntu BlueZ bug #2045931](https://bugs.launchpad.net/bluez/+bug/2045931)).

Verify the connection on the robot:

```bash
bluetoothctl devices
bluetoothctl info <CONTROLLER_MAC>
udevadm info -q property -n /dev/input/js0 | grep '^ID_BUS=bluetooth$'
sudo jstest --event /dev/input/js0
```

---

## Recover from a device status read failure

If a device status read encounters a serial fault, motion control is disabled while the robot attempts to restore communication and verify each servo is released. If the fault persists, check the servo and AT32 MCU connections and power supply, then reopen the Device Status page. Contact support if recovery still fails.
