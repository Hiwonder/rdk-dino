# 构建和部署 VL53L0X 测距启动器

`tof-distance-service` 直接以 Python 脚本交付。源文件用 `#!/usr/bin/env python3` 指定解释器，运行时使用 `adafruit-circuitpython-vl53l0x` 和 `adafruit-extended-bus` 两个包。[测距脚本源码](../scripts/tof-distance-service.py)

## 构建 robotd 并安装测距脚本

在项目根目录执行。第一条命令生成 `target/release/robotd`，第二条命令把 Python 脚本复制到同一目录，命名为 `tof-distance-service` 并设置可执行权限。

```bash
cargo build --release --locked -p robotd --bin robotd
install -D -m 0755 -- scripts/tof-distance-service.py target/release/tof-distance-service
```

在源码目录开发时，也可以用符号链接部署脚本。构建 `robotd` 后，如果 `target/release/tof-distance-service` 尚未创建，在项目根目录执行以下命令。

```bash
ln -sT -- ../../scripts/tof-distance-service.py target/release/tof-distance-service
```

## 指定 I²C 总线并验证

`robotd` 在启动时从自身可执行文件所在目录查找 `tof-distance-service`。`--tof-bus` 默认值为 `5`。本项目调试的 RDK X5 MD V0.2 上，VL53L0X 实测位于 `/dev/i2c-3`，地址为 `0x29`。在这块板的 `robotd` 启动命令中加入 `--tof-bus 3`，测距脚本会收到 `--bus 3`。[参数定义](../robotd/src/main.rs#L383) · [测距子进程启动逻辑](../robotd/src/obstacle.rs#L232)

安装启动器后，在下一次启动 `robotd` 时通过 `robot.obstacleStatus` 验证。`sensor_status` 为 `valid` 且 `distance_mm` 有数值时，说明 `robotd` 已收到有效的距离数据。若日志出现 `single-zone sensor launcher not installed`，检查启动器是否位于当前运行的 `robotd` 可执行文件旁。[查找启动器的逻辑](../robotd/src/obstacle.rs#L242)
