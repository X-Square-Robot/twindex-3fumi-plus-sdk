#!/usr/bin/env python3
# device 样例：读设备标识，并触发一次固件版本查询（0xBB）。
# 用法：PYTHONPATH=build/python python3 examples/python/device_demo.py [串口] [--no-dtr]
#
# 首次调用 device() 会向设备发 0xBB 并最多等 1 s，之后走缓存；查询失败只是
# version 为 None 并记一条告警，不抛异常。版本三个 u32 用 format_version 显示成可读文本。

import sys

import exohand

import sample_args


def version_text(version):
    """版本号拼成 26.11.04.00（每字节十进制）；字节超出 0–99 时退回十六进制形式。"""
    text = exohand.format_version(version)
    if text:
        return text
    return "%02X.%02X.%02X.%02X" % (
        (version >> 24) & 0xFF,
        (version >> 16) & 0xFF,
        (version >> 8) & 0xFF,
        version & 0xFF,
    )


def main():
    args = sample_args.parse(
        sys.argv[1:], "device()：设备标识（端口/侧别/USB 序列号）+ 固件版本",
        example="/dev/ttyACM0",
    )
    try:
        hand = sample_args.open_hand(args)
    except exohand.ExoException as e:
        print(f"[FAIL] 打开失败（{sample_args.enum_name(e.code)}）：{e}")
        return 1
    except RuntimeError as e:
        print(f"[FAIL] {e}")
        return 1

    info = hand.device()  # 第一次调用才会问设备要版本
    print(f"端口       {info.tty_path}")
    print(f"侧别       {sample_args.SIDE_TEXT.get(info.side, info.side)}")
    print(f"USB 序列号 {info.usb_serial}")
    if info.version is not None:
        print(f"固件版本   {version_text(info.version.firmware)}")
        print(f"引导版本   {version_text(info.version.bootloader)}")
        print(f"硬件版本   {version_text(info.version.hardware)}")
    else:
        print("固件版本   查询失败（设备未应答 0xBB；不代表设备有问题）")

    cached = hand.device()  # 缓存，不再通信
    print(f"再次读取   走缓存，端口仍为 {cached.tty_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
