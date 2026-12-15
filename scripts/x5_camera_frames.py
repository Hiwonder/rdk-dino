#!/usr/bin/python3
"""将 X5 的 NV12 接入 mediad 的本机 UYVY 接口。"""

import argparse
import contextlib
import signal
import socket
import struct
import sys
import time


@contextlib.contextmanager
def capture():
    """固定已验证的 ISP 模式，因为 SDK 的自动选择可能忽略请求的小分辨率。"""
    from hobot_vio import libsrcampy

    camera = libsrcampy.Camera()
    if camera.open_cam(0, -1, 30, 1920, 1080) != 0:
        raise RuntimeError('IMX219 初始化失败')
    try:
        yield camera
    finally:
        camera.close_cam()


def resize_uyvy(frame, width, height):
    """分别缩放亮度与交错色度，保留 NV12 的 U/V 顺序，避免 RGB 往返转换。"""
    import cv2
    import numpy as np

    if frame is None or len(frame) != 1920 * 1080 * 3 // 2:
        raise ValueError(f'预期 1920×1080 NV12，实际 {len(frame) if frame is not None else 0} 字节')
    pixels = np.frombuffer(frame, dtype=np.uint8)
    luma = pixels[:1920 * 1080].reshape(1080, 1920)
    chroma = pixels[1920 * 1080:].reshape(540, 960, 2)
    packed = np.empty((height, width // 2, 4), dtype=np.uint8)
    packed[:, :, 1::2] = cv2.resize(luma, (width, height), interpolation=cv2.INTER_AREA).reshape(height, width // 2, 2)
    packed[:, :, 0::2] = cv2.resize(chroma, (width // 2, height), interpolation=cv2.INTER_AREA)
    return packed


def main():
    """只接受启动器传入的已绑定监听套接字，避免检查空闲端口和实际绑定之间的竞争。"""
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--listen-fd', type=int)
    mode.add_argument('--probe', type=int, metavar='FRAMES')
    args = parser.parse_args()
    if args.probe is not None and args.probe < 1:
        parser.error('至少采一帧')
    # SIGTERM 也应进入 finally 释放相机。
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    import cv2

    cv2.setNumThreads(1)
    with capture() as camera:
        if args.probe is not None:
            start = time.monotonic()
            for _ in range(args.probe):
                pixels = resize_uyvy(camera.get_img(1), 640, 360)
            print(f'{args.probe} 帧，640×360 UYVY，每帧 {pixels.nbytes} 字节，耗时 {time.monotonic()-start:.2f} 秒')
            return
        with socket.socket(fileno=args.listen_fd) as server:
            client, _ = server.accept()
            with client:
                client.settimeout(3)
                header = struct.pack('<I', 640 * 360 * 2)
                while True:
                    pixels = resize_uyvy(camera.get_img(1), 640, 360)
                    client.sendall(header)
                    client.sendall(memoryview(pixels).cast('B'))


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
