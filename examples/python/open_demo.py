#!/usr/bin/env python3
# open 样例：打开串口（4 Mbps 8N1，延迟 2 s 后置 DTR），确认链路可用后关闭。
# 用法：PYTHONPATH=build/python python3 examples/python/open_demo.py [串口] [--no-dtr]
#
# 设备节点不给时按枚举结果自动选，要求恰好一台。--no-dtr 给 pty 假设备用：
# 真设备必须 DTR=1 才收发业务数据；pty 不支持置位，打开时会报错。
# 本样例只建链、不读数据；state 的用法见 state_demo.py。

import sys

import exohand

import sample_args


def main():
    args = sample_args.parse(
        sys.argv[1:], "open()：打开串口并按协议要求置 DTR，确认链路可用",
        example="/dev/ttyACM0",
    )
    try:
        path = sample_args.resolve_port(args)
        print(f"[..] 准备打开 {path}（DTR={'不置位' if args.no_dtr else '2 s 后置 1'}）")
        hand = sample_args.open_hand(args)
    except exohand.ExoException as e:
        print(f"[FAIL] 打开失败（{sample_args.enum_name(e.code)}）：{e}")
        return 1
    except RuntimeError as e:
        print(f"[FAIL] {e}")
        return 1

    del hand  # 显式断开：析构会停读取线程、关串口
    print("[OK] 已打开并启动读取线程；句柄释放即断开")
    return 0


if __name__ == "__main__":
    sys.exit(main())
