# ID200 IMU 标定文件拷贝记录

2026-11-20 12:02:36（UTC+08:00），从 `/mnt/mmc` 下的 RK3566 WonderDuck rootfs（`/dev/mmcblk1p3`，ext4）补齐本机 X5 的四份 ID200 标定文件。

两台主机均使用 HX 总线。源配置的串口为 `/dev/ttyS3`，本机为 `/dev/ttyS1`。Studio 和 `robotd` 校验报告时都会检查 `source.port`，因此将副本中的该字段设为 `/dev/ttyS1`。逐字节比对确认四份副本的差异均限于这一处。位置对应源机自己的活动备份与 Studio 默认备份，其中两份陀螺仪报告来自不同日期的采集。

| 用途 | 源文件 | 目标文件 | 大小（字节） |
| --- | --- | --- | ---: |
| 活动加速度备份 | `/mnt/mmc/etc/robot/imu-accel.json` | `/etc/robot/imu-accel.json` | 5091967 |
| 活动陀螺仪备份 | `/mnt/mmc/etc/robot/imu-gyro-fixed.json` | `/etc/robot/imu-gyro-fixed.json` | 308881 |
| Studio 默认加速度备份 | `/mnt/mmc/etc/robot/calibration-defaults/imu-accel.json` | `/etc/robot/calibration-defaults/imu-accel.json` | 5091967 |
| Studio 默认陀螺仪备份 | `/mnt/mmc/etc/robot/calibration-defaults/imu-gyro-fixed.json` | `/etc/robot/calibration-defaults/imu-gyro-fixed.json` | 604587 |

## 校验结果

四份目标文件均为 `root:root`、`0644`，通过 Studio 的报告校验，包括串口、IMU ID、采样与拟合一致性和验证残差。加速度报告也通过了已安装参数的校验。[加速度校验](../extensions/wonderduck_studio/console/vendor/imu/imu_accel_calibration.py#L440) · [陀螺仪校验](../extensions/wonderduck_studio/console/vendor/imu/imu-calibrate-gyro.py#L213)

```bash
stat -c '%a %U:%G %s %n' /etc/robot/{,calibration-defaults/}imu-{accel,gyro-fixed}.json
sha256sum /mnt/mmc/etc/robot/{,calibration-defaults/}imu-{accel,gyro-fixed}.json \
  /etc/robot/{,calibration-defaults/}imu-{accel,gyro-fixed}.json
```

```text
983824ad1b216d69041cae50fb86180230109a9960a5c76d752aa48da7259990  /mnt/mmc/etc/robot/imu-accel.json
94b46cc2600b790eb6ffe3aa2aaec9594f9c231df899ba731822945a09e04a9f  /mnt/mmc/etc/robot/imu-gyro-fixed.json
983824ad1b216d69041cae50fb86180230109a9960a5c76d752aa48da7259990  /mnt/mmc/etc/robot/calibration-defaults/imu-accel.json
cb631688cc93045346916aa50bc641db0f70dceae50e069c92033256960db9ef  /mnt/mmc/etc/robot/calibration-defaults/imu-gyro-fixed.json
e6f7c5db47ef262ea249127880afb9701ae94bb97b9a2ff4dc354dd1311732b2  /etc/robot/imu-accel.json
c1e587525c1c80699553db52dcce5d5d9fbcde2e5d5886556c8d71054a41803a  /etc/robot/imu-gyro-fixed.json
e6f7c5db47ef262ea249127880afb9701ae94bb97b9a2ff4dc354dd1311732b2  /etc/robot/calibration-defaults/imu-accel.json
28562cf064fd3d73ad5bdcfb61e5c1c74d12eb03099bd4ea7f8068436d75b852  /etc/robot/calibration-defaults/imu-gyro-fixed.json
```

## MCU 状态

拷贝后，`/run/robotd.log:545` 在本地时间 12:02:49 仍记录 `MCU persistent calibration storage is damaged`。主机上的备份已可供 Studio「IMU 校准 → 躯体 IMU → 恢复默认」读取，MCU 写入与回读验收待执行。
