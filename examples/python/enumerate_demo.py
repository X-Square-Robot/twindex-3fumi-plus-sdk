#!/usr/bin/env python3
# enumerate 样例：不打开串口，只按 VID/PID 列出识别到的外骨骼。
# 用法：PYTHONPATH=build/python python3 examples/python/enumerate_demo.py
#
# enumerate() 只读 /sys/class/tty 下的设备属性，不需要串口权限；只有 open() 才需要
# uaccess / dialout。侧别由 USB PID 判定（D301 左 / D302 右），序列号来自 USB 描述符。

import sys

import exohand

import sample_args


def main():
    sample_args.parse(sys.argv[1:], "enumerate()：列出按 VID 0483 / PID D301（左）D302（右）识别到的设备")

    devices = exohand.ExoHand.enumerate()
    if not devices:
        print("未发现外骨骼设备（VID 0483 / PID D301 左 或 D302 右）")
        return 0

    print(f"{'端口':<16} {'侧别':<8} USB 序列号")
    for device in devices:
        side = sample_args.SIDE_TEXT.get(device.side, device.side)
        print(f"{device.tty_path:<16} {side:<8} {device.usb_serial}")
    print(f"共 {len(devices)} 台。侧别由 USB PID 判定；序列号是 USB 描述符里的，不是板卡 SN。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
