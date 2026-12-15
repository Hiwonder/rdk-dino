#!/usr/bin/python3
"""在 WonderDuck X5 的 J7 上保持相机使能，重复读取 IMX219 芯片 ID。"""

import argparse
import ctypes as ct
import os
import shutil
import signal
import subprocess
import sys
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path


class LineRequest(ct.Structure):
    """对应板载 libgpiod 1.x 的请求结构，支持先保留 GPIO 原方向再取样。"""

    _fields_ = [('consumer', ct.c_char_p), ('request_type', ct.c_int), ('flags', ct.c_int)]


def checked(result):
    """保留内核错误码，方便区分引脚占用、权限不足和设备缺失。"""
    if result is None or result == -1:
        error = ct.get_errno()
        raise OSError(error, os.strerror(error))
    return result


def check_board():
    """同一编号在其他载板上可能接了不同外设，只在已核对的映射且 CSI0 空闲时测试。"""
    tree = Path('/proc/device-tree')
    vcon = tree / 'soc/cam/vcon@0'
    model = (tree / 'model').read_bytes().rstrip(b'\0').decode()
    bus = int.from_bytes((vcon / 'bus').read_bytes(), 'big')
    en = int.from_bytes((vcon / 'gpio_oth').read_bytes(), 'big')
    chip = Path('/sys/class/gpio/gpiochip347/label').read_text().strip()
    if (model, bus, en, chip) != ('D-Robotics X5 MD V0.2', 6, 353, '34130000.gpio'):
        raise RuntimeError(f'J7 映射不匹配（{model}, I²C{bus}, GPIO{en}, {chip}）')
    status = Path('/sys/class/vps/mipi_host0/status/user').read_text()
    counts = {}
    for row in status.splitlines():
        key, _, value = row.partition(':')
        counts[key.strip()] = value.strip()
    if any(counts.get(key) != '0' for key in ('user', 'init', 'start')):
        raise RuntimeError('CSI0 正在使用或状态未知，请在采集结束后运行')
    if Path('/sys/bus/i2c/devices/6-0010/driver').exists():
        raise RuntimeError('I²C6 的 0x10 已绑定内核驱动，请通过该驱动测试')
    if not os.access('/dev/i2c-6', os.R_OK | os.W_OK):
        raise RuntimeError('需要当前用户具有 /dev/i2c-6 读写权限')


@contextmanager
def enable_line():
    """字符设备独占 J7 的 EN，取样和中断退出时都恢复原来的方向和输出值。"""
    api = ct.CDLL('libgpiod.so.2', use_errno=True)
    ptr, integer = ct.c_void_p, ct.c_int
    for name, result, args in (
        ('gpiod_chip_open_by_label', ptr, [ct.c_char_p]),
        ('gpiod_chip_close', None, [ptr]),
        ('gpiod_chip_get_line', ptr, [ptr, ct.c_uint]),
        ('gpiod_line_request', integer, [ptr, ct.POINTER(LineRequest), integer]),
        ('gpiod_line_release', None, [ptr]),
        ('gpiod_line_direction', integer, [ptr]),
        ('gpiod_line_get_value', integer, [ptr]),
        ('gpiod_line_set_direction_input', integer, [ptr]),
        ('gpiod_line_set_direction_output', integer, [ptr, integer]),
    ):
        function = getattr(api, name)
        function.restype, function.argtypes = result, args

    with ExitStack() as cleanup:
        chip = checked(api.gpiod_chip_open_by_label(b'34130000.gpio'))
        cleanup.callback(api.gpiod_chip_close, chip)
        line = checked(api.gpiod_chip_get_line(chip, 6))  # GPIO353 = 347 + 6
        request = LineRequest(b'j7-imx219-test', 1, 0)  # GPIOD_LINE_REQUEST_DIRECTION_AS_IS
        checked(api.gpiod_line_request(line, ct.byref(request), 0))
        cleanup.callback(api.gpiod_line_release, line)
        direction = api.gpiod_line_direction(line)
        if direction not in (1, 2):
            raise RuntimeError('无法确定 GPIO353 原方向')
        value = checked(api.gpiod_line_get_value(line))
        try:
            yield api, line
        finally:
            if direction == 1:  # GPIOD_LINE_DIRECTION_INPUT
                checked(api.gpiod_line_set_direction_input(line))
                print('GPIO353 已恢复为输入', flush=True)
            else:
                checked(api.gpiod_line_set_direction_output(line, value))
                print(f'GPIO353 已恢复为输出 {value}', flush=True)


def sample(tool, level, count, interval):
    """每次只发送寄存器指针并读两字节，保留原始结果以便与示波器波形对应。"""
    command = [tool, '-y', '6', 'w2@0x10', '0x00', '0x00', 'r2']
    matches = other = errors = 0
    start = time.monotonic()
    try:
        for index in range(1, count + 1):
            elapsed = time.monotonic() - start
            try:
                result = subprocess.run(command, capture_output=True, text=True, timeout=2)
                if result.returncode:
                    errors += 1
                    detail = result.stderr.strip() or f'i2ctransfer 退出码 {result.returncode}'
                elif result.stdout.lower().split() == ['0x02', '0x19']:
                    matches += 1
                    detail = 'ID=0x0219'
                else:
                    other += 1
                    detail = f'其他响应 {result.stdout.strip()!r}'
            except subprocess.TimeoutExpired:
                errors += 1
                detail = 'I²C 读取超时'
            print(f'EN={level}  #{index}/{count}  +{elapsed:.3f}s  {detail}', flush=True)
            if index < count:
                time.sleep(interval)
    finally:
        total = matches + other + errors
        if total:
            print(f'EN={level}  正确 ID {matches}/{total}（{matches/total:.1%}），'
                  f'其他响应 {other}，读取错误 {errors}', flush=True)
    return matches


def main():
    """低电平可选作对照，退出码以 EN 高电平下全部读对为通过条件。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--count', type=int, default=25, help='使能状态的读取次数，默认 25')
    parser.add_argument('--interval-ms', type=int, default=100, help='两次读取之间的等待毫秒数，默认 100')
    parser.add_argument('--low-control', action='store_true', help='先在 EN 低电平下读 6 次作为对照')
    args = parser.parse_args()
    if args.count < 1 or args.interval_ms < 0:
        parser.error('--count 须大于 0，--interval-ms 须大于或等于 0')
    tool = shutil.which('i2ctransfer')
    if not tool:
        raise RuntimeError('缺少 i2c-tools 提供的 i2ctransfer')
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, signal.default_int_handler)
    check_board()
    phases = [(0, 6), (1, args.count)] if args.low_control else [(1, args.count)]
    print('J7  I²C6  地址 0x10  寄存器 0x0000  预期 ID=0x0219', flush=True)
    with enable_line() as (api, line):
        for level, count in phases:
            checked(api.gpiod_line_set_direction_output(line, level))
            time.sleep(0.12)  # 等待模组供电或复位释放后再发第一笔事务。
            if checked(api.gpiod_line_get_value(line)) != level:
                raise RuntimeError(f'GPIO353 电平回读与设定 {level} 不符')
            matches = sample(tool, level, count, args.interval_ms / 1000)
    return 0 if matches == args.count else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, RuntimeError) as error:
        print(f'测试未完成，{error}', file=sys.stderr)
        sys.exit(2)
