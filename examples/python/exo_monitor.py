#!/usr/bin/env python3
# 外骨骼设备监视样例：列出设备，或连上指定串口打印编码器角度。
#
#   PYTHONPATH=build/python python3 examples/python/exo_monitor.py
#   PYTHONPATH=build/python python3 examples/python/exo_monitor.py --port /dev/ttyACM0
#   PYTHONPATH=build/python python3 examples/python/exo_monitor.py --port /dev/ttyACM0 --seconds 5
#   PYTHONPATH=build/python python3 examples/python/exo_monitor.py --port /dev/ttyACM0 --delta
#   PYTHONPATH=build/python python3 examples/python/exo_monitor.py --port /dev/pts/3 --no-dtr

import sys
import time

import exohand

import sample_args

# 静止噪声实测 ≤0.05°，取 0.5° 区分「真动了」与「读数抖动」。
MOVE_THRESHOLD_DEG = 0.5


def print_usage(program):
    print("外骨骼设备监视：不带 --port 只列设备，给了就连接并打印编码器角度")
    print(f"用法：{program} [--port <串口>] [--seconds N] [--no-dtr] [--delta]")
    print("  不带 --port    只列出识别到的设备后退出")
    print("  --port <串口>  打开并监视该串口，如 /dev/ttyACM0")
    print("  --seconds N    监视时长，默认 2 秒")
    print("  --delta        只读：以首帧为基准打印各关节变化量，并列出动了哪些关节")
    print("  --no-dtr       open 后不置 DTR（pty 等不支持 DTR 的场景）")
    print("  -h, --help     显示本说明并退出")
    print(f"示例：{program} --port /dev/ttyACM0 --seconds 5")


def print_devices():
    devices = exohand.ExoHand.enumerate()
    if not devices:
        print("未发现外骨骼设备（VID 0483 / PID D301 左 或 D302 右）")
        return
    print(f"{'端口':<16} {'侧别':<8} USB 序列号")
    for device in devices:
        side = sample_args.SIDE_TEXT.get(device.side, device.side)
        print(f"{device.tty_path:<16} {side:<8} {device.usb_serial}")


def print_encoder(state):
    angles = "".join(f" J{i}={angle:7.2f}" for i, angle in enumerate(state.joint_deg))
    print(f"角度(°):{angles}  异常=0x{state.fault_bits:08X}")


def print_delta(baseline, state):
    parts = []
    moved = []
    for i, angle in enumerate(state.joint_deg):
        delta = angle - baseline[i]
        parts.append(f" J{i}={delta:+7.2f}")
        if abs(delta) >= MOVE_THRESHOLD_DEG:
            moved.append(f"J{i}")
    print(f"Δ(°):{''.join(parts)}  动: {','.join(moved) if moved else '-'}"
          f"  异常=0x{state.fault_bits:08X}")


def main():
    port = ""
    seconds = 2
    assert_dtr = True
    delta_mode = False

    index = 1
    while index < len(sys.argv):
        arg = sys.argv[index]
        if arg == "--port" and index + 1 < len(sys.argv):
            index += 1
            port = sys.argv[index]
        elif arg == "--seconds" and index + 1 < len(sys.argv):
            index += 1
            seconds = sample_args.atoi(sys.argv[index])
        elif arg == "--no-dtr":
            assert_dtr = False
        elif arg == "--delta":
            delta_mode = True
        elif arg in ("-h", "--help"):
            print_usage(sys.argv[0])
            return 0
        else:
            print(f"未知参数：{arg}", file=sys.stderr)
            return 2
        index += 1

    print_devices()
    if not port:
        return 0

    try:
        options = exohand.OpenOptions()
        options.assert_dtr = assert_dtr
        hand = exohand.ExoHand.open(port, options)

        info = hand.device()
        if info.version is not None:
            print(f"\n已连接 {port}（固件 {info.version.firmware} / "
                  f"Bootloader {info.version.bootloader} / 硬件 {info.version.hardware}）")
        else:
            print(f"\n已连接 {port}（版本未取到）")

        baseline = None
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            encoder = hand.state()
            if encoder is not None:
                if not delta_mode:
                    print_encoder(encoder)
                elif baseline is None:
                    baseline = tuple(encoder.joint_deg)
                    angles = "".join(
                        f" J{i}={angle:7.2f}" for i, angle in enumerate(baseline)
                    )
                    print(f"基准(°):{angles}")
                else:
                    print_delta(baseline, encoder)
            else:
                print("等待上报…")
            time.sleep(0.2)
        if hand.state() is None:
            print("未收到任何上报；设备若被其他工具切到 SDO（0xB0/0xB5），需复位后重连")
        return 0
    except exohand.ExoException as e:
        print(f"错误（{sample_args.enum_name(e.code)}）：{e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
