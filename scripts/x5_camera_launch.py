#!/usr/bin/python3 -I
"""在 X5 上启动直接读取 CSI 相机的 mediad。"""

import argparse
import contextlib
import fcntl
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_STATE = SCRIPT_DIR.parent / 'media-runtime-candidate'
MEDIAD = SCRIPT_DIR.parent / 'target' / 'release' / 'mediad'
SDK = Path.home() / '.local/share/rdkdino-dev/gstreamer-1.22.12'
PREFIX = SDK.parent / 'x5-media'

# 与 robotd-params 的 QUALITY_LABELS 保持一致，以便两种板型共用参数文件。
CAMERA_QUALITIES = ('1080p30', '960p30', '960p21', '720p30', '720p15', '360p30')
DEFAULT_CAMERA_QUALITY = '720p30'


@contextlib.contextmanager
def lock_file(path):
    """保持锁文件的 inode，保证同时运行的检查和启动看到同一把锁。"""
    with path.open('a+b') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def media_environment():
    """只向媒体子进程注入 SDK 和经过筛选的插件，避免影响板载相机 SDK。"""
    env = os.environ.copy()
    env.update(LD_LIBRARY_PATH=f'{SDK}/lib:{PREFIX}/lib',
               GST_PLUGIN_SYSTEM_PATH_1_0=f'{SDK}/lib/gstreamer-1.0',
               GST_PLUGIN_PATH_1_0=str(PREFIX / 'plugins'),
               GST_REGISTRY_1_0=str(PREFIX / 'registry.bin'))
    return env


def stop_child(child):
    """驱动退出偶尔会阻塞，给正常清理留出时间后再回收子进程。"""
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def camera_settings(params):
    """一次读取档位和内参，保证两者来自同一份机器人配置。"""
    try:
        try:
            import tomllib
        except ImportError:  # Ubuntu 22.04 的系统 Python 为 3.10。
            import tomli as tomllib
        with params.open('rb') as handle:
            media = tomllib.load(handle).get('media', {})
        if not isinstance(media, dict):
            raise ValueError('[media] 应为 TOML 表')
    except FileNotFoundError:
        return DEFAULT_CAMERA_QUALITY, '', None, 'gcc'
    except (OSError, ImportError, ValueError, OverflowError) as error:
        print(f'{params} 的媒体参数无法加载（{error}），使用 {DEFAULT_CAMERA_QUALITY} 和 Alpha 模组标定',
              file=sys.stderr)
        return DEFAULT_CAMERA_QUALITY, '', None, 'gcc'

    quality = media.get('quality', DEFAULT_CAMERA_QUALITY)
    if quality not in CAMERA_QUALITIES:
        print(f'{params} 的 [media].quality 无效（{quality!r}），使用 {DEFAULT_CAMERA_QUALITY}',
              file=sys.stderr)
        quality = DEFAULT_CAMERA_QUALITY
    bitrate = media.get('bitrate')
    if not (type(bitrate) is int and 100_000 <= bitrate <= 20_000_000):
        bitrate = None
    cc = media.get('congestion_control', 'gcc')
    if cc not in ('disabled', 'homegrown', 'gcc'):
        cc = 'gcc'
    return quality, camera_intrinsics(params, media.get('intrinsics')), bitrate, cc


def camera_intrinsics(params, measured):
    """校验中心裁剪的实测内参，缺省值由 mediad 按 Alpha 模组标定换算。"""
    if measured is None:
        return ''
    try:
        if not isinstance(measured, dict):
            raise ValueError('[media.intrinsics] 应为 TOML 表')
        width, height = measured['width'], measured['height']
        if (type(width) is not int or type(height) is not int or not 0 < width <= 0xffffffff
                or not 0 < height <= 0xffffffff or (width * 360 != height * 640 and width * 3 != height * 4)):
            raise ValueError('标定尺寸应对应 640×360 未旋转图像或其等比例分辨率')
        distortion = measured.get('distortion', [])
        if not isinstance(distortion, list) or len(distortion) not in (0, 5):
            raise ValueError('distortion 需要 0 或 5 个 OpenCV 系数')
        values = [measured[key] for key in ('fx', 'fy', 'cx', 'cy')]
        if (not all(type(v) in (int, float) and math.isfinite(v) for v in values + distortion)
                or min(values[:2]) <= 0):
            raise ValueError('内参须为有限数值，焦距须为正数')
        # 仅序列化已校验的数值，不把其他机器人参数写进运行时文件。
        return (f'\n[media.intrinsics]\nwidth = {width}\nheight = {height}\n'
                + ''.join(f'{key} = {float(value)!r}\n' for key, value in zip(('fx', 'fy', 'cx', 'cy'), values))
                + f'distortion = {[float(v) for v in distortion]}\n')
    except (KeyError, ValueError, OverflowError) as error:
        print(f'{params} 的相机内参无法加载（{error}），使用 Alpha 模组标定', file=sys.stderr)
        return ''


def run_media(args, state):
    """保持合成预览独立，使测试画面不受真实相机配置影响。"""
    config = state / ('x5-test.toml' if args.test else 'x5-camera.toml')
    source = 'test' if args.test else 'camera'
    quality, calibration, bitrate, cc = ('360p30', '', None, 'disabled') if args.test else camera_settings(args.params)
    if not args.test and quality in ('960p30', '960p21') and not calibration:
        calibration = (
            '\n[media.intrinsics]\nwidth = 1280\nheight = 960\n'
            'fx = 1070.36\nfy = 1070.36\ncx = 640.0\ncy = 480.0\ndistortion = []\n'
        )
    bitrate_line = f'bitrate = {bitrate}\n' if bitrate is not None else ''
    config.write_text(f'[media]\nsource = "{source}"\nquality = "{quality}"\n{bitrate_line}congestion_control = "{cc}"\n'
                      f'{calibration}\n[duck_detector]\nenabled = false\n', encoding='utf-8')
    command = [str(MEDIAD), '--host', args.host, '--port', str(args.port),
               '--web-port', str(args.web_port), '--no-remote', '--rotate', '0',
               '--config', str(config), '--frame-socket', str(state / 'webpadd-media.sock'),
               '--token', '/dev/null/no-token']
    for service in ('robot', 'tof', 'config', 'pad', 'updater'):
        command.extend([f'--{service}-socket', '/dev/null/disabled.sock'])
    if not args.test:
        command.extend(['--camera-device', 'x5-imx219'])
    if not args.test and Path('/usr/hobot/bin/cam-service').is_file():
        deadline = time.monotonic() + 12.0
        waited = False
        while time.monotonic() < deadline:
            if subprocess.run(['pgrep', '-x', 'cam-service'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
                if waited:
                    time.sleep(0.5)
                break
            waited = True
            time.sleep(0.25)

    env = media_environment()
    max_attempts = 1 if args.test else 4
    for attempt in range(1, max_attempts + 1):
        started = time.monotonic()
        media = subprocess.Popen(command, env=env)
        try:
            rc = media.wait()
        finally:
            stop_child(media)
        if rc == 0:
            return 0
        elapsed = time.monotonic() - started
        # 开机阶段 ISP/VSE 偶发竞态（如 vs-isp err=-22）会在几秒内快速退出，
        # 在此立即重试可避免 10s 退避后被运动控制推迟相机启动。
        if attempt < max_attempts and elapsed < 6.0:
            print(f'mediad 启动早期退出（rc={rc}, {elapsed:.1f}s），1 秒后重试（{attempt}/{max_attempts - 1}）', file=sys.stderr)
            time.sleep(1.0)
            continue
        return 2
    return 2


def main():
    """沿用 robotd 的预检退出码，构建缺失时在启动子进程前给出明确提示。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--test', action='store_true')
    parser.add_argument('--params', type=Path, default=Path('/etc/robot/robotd.toml'),
                        help='提供 [media].quality 和中心裁剪 [media.intrinsics] 的 robotd 参数文件')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8443)
    parser.add_argument('--web-port', type=int, default=18080)
    args = parser.parse_args()
    if os.geteuid() == 0:
        parser.error('请以具备摄像头权限的普通用户运行')
    state = Path(os.environ.get('MEDIA_RUNTIME_DIR', DEFAULT_STATE))
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    with lock_file(state / 'camera-launch.lock'):
        with lock_file(state / 'webpadd-media.sock.lock'):
            pass
        if not MEDIAD.is_file() or not os.access(MEDIAD, os.X_OK):
            print(f'缺少可执行的 {MEDIAD}，请先构建 mediad release', file=sys.stderr)
            return 2
        if args.check:
            if not (PREFIX / 'plugins/libgstrswebrtc.so').is_file():
                print('X5 媒体运行时尚未准备好', file=sys.stderr)
                return 2
            if args.test:
                return 0
            if not (PREFIX / 'plugins/libgstx5imx219.so').is_file():
                print('缺少 X5 IMX219 采集插件', file=sys.stderr)
                return 2
            status = Path('/sys/class/vps/mipi_host0/status/cfg')
            if not status.exists() or status.read_text().strip() != 'not inited':
                return 1
            # SDK 初始化与读帧放在启动阶段，避免超过 robotd 的三秒预检时限。
            return 0 if Path('/dev/mipi_host0').is_char_device() else 1
        return run_media(args, state)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except BlockingIOError:
        sys.exit(3)
    except KeyboardInterrupt:
        sys.exit(0)
