#!/usr/bin/env python3
# open_detected 样例：按 USB PID 自动识别并打开唯一一台外骨骼，打印侧别后断开。
# 用法：PYTHONPATH=build/python python3 examples/python/open_detected_demo.py [--side left|right] [--no-dtr]
#
# 侧别来源是 USB PID（D301 左 / D302 右），不是物理形态。两台同时接入时必须用
# --side 指定，否则报错并列出候选；枚举不到设备时改用 open_demo 显式给串口。

import sys

import exohand

import sample_args


def main():
    args = sample_args.parse(
        sys.argv[1:], "open_detected()：按 USB PID 自动识别并打开唯一一台外骨骼",
        value_options=("--side",),
        extra_usage="      --side <left|right>  只打开该侧；省略时要求恰好枚举到一台",
        example="--side left",
    )

    wanted = exohand.Side.Unknown
    side_arg = args.values.get("--side", "")
    if side_arg:
        if side_arg == "left":
            wanted = exohand.Side.Left
        elif side_arg == "right":
            wanted = exohand.Side.Right
        else:
            print(f"[FAIL] --side 只接受 left / right（收到 {side_arg}）")
            return 2

    options = exohand.OpenOptions()
    options.assert_dtr = not args.no_dtr

    try:
        hand = exohand.ExoHand.open_detected(wanted, options)
    except exohand.ExoException as e:
        print(f"[FAIL] 自动识别失败（{sample_args.enum_name(e.code)}）：{e}")
        return 1
    except RuntimeError as e:
        print(f"[FAIL] {e}")
        return 1

    info = hand.device()
    print(f"[OK] 已自动识别并打开 {info.tty_path}，侧别 "
          f"{sample_args.SIDE_TEXT.get(info.side, info.side)}，"
          f"序列号 {info.usb_serial or '（空）'}")
    print("     侧别取自 USB PID；只看列表不建链用 enumerate_demo，显式串口用 open_demo")
    del hand  # 显式断开：析构会停读取线程、关串口
    return 0


if __name__ == "__main__":
    sys.exit(main())
