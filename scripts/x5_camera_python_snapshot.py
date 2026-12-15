#!/usr/bin/python3
"""复测 J7 相机的 Python 缩放原型，将最后一帧保存为 JPEG。"""

import argparse
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2

from x5_camera_frames import capture, resize_uyvy


def main():
    """沿用旧原型的取帧、线程数和计时范围，JPEG 编码放在采集结束后。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frames', type=int, default=60, help='采集并缩放的帧数，默认 60')
    parser.add_argument('--output', type=Path, help='新 JPEG 的路径，默认在 /tmp 下按时间命名')
    args = parser.parse_args()
    if args.frames < 1:
        parser.error('--frames 至少为 1')
    output = args.output or Path('/tmp') / f'imx219-python-{datetime.now():%Y%m%d-%H%M%S-%f}.jpg'
    if output.suffix.lower() not in ('.jpg', '.jpeg'):
        parser.error('--output 需要 .jpg 或 .jpeg 扩展名')
    if output.exists():
        parser.error(f'请使用新的输出文件名，{output} 已存在')

    signal.signal(signal.SIGTERM, signal.default_int_handler)
    cv2.setNumThreads(1)
    with capture() as camera:
        start = time.monotonic()
        for _ in range(args.frames):
            pixels = resize_uyvy(camera.get_img(1), 640, 360)
        elapsed = time.monotonic() - start

    # 原型按 [U, Y0, V, Y1] 存放每两个像素，OpenCV 转色接受每像素两字节的视图。
    bgr = cv2.cvtColor(pixels.reshape(360, 640, 2), cv2.COLOR_YUV2BGR_UYVY)
    ok, jpeg = cv2.imencode('.jpg', bgr)
    if not ok:
        raise RuntimeError('JPEG 编码失败')
    with output.open('xb') as image:
        image.write(jpeg)
    print(f'{args.frames} 帧，640×360 UYVY，每帧 {pixels.nbytes} 字节，采集与缩放耗时 {elapsed:.2f} 秒')
    print(f'最后一帧已保存到 {output.resolve()}')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, RuntimeError, ValueError, cv2.error) as error:
        sys.exit(f'复测失败，{error}')
