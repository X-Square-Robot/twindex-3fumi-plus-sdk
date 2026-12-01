#!/usr/bin/env python3
# state 样例：轮询读取最近一帧编码器（7 路角度 + 故障位，单位度）。
# 用法：PYTHONPATH=build/python python3 examples/python/state_demo.py [串口] [--no-dtr]
#
# 设备上电即周期上报，state() 只读缓存、不发起通信，也不提供上报开关/降频。
# 刚打开的瞬间缓存还是空的，取不到就是 None，继续等即可。设备按 ~5 Hz 出帧，
# 轮询间隔小于一帧会连续读到同一帧，属正常。
# 帧里没有设备时间戳：received_at_us 是主机收到该帧的时刻（steady_clock），
# 帧龄 = time.monotonic() - received_at_us，只能在本进程内比新旧。

import sys
import time

import exohand

import sample_args


def main():
    args = sample_args.parse(
        sys.argv[1:], "state()：轮询最近一帧编码器角度（7 路，度）与故障位",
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

    header = " ".join(f"      J{i}" for i in range(exohand.kJointCount))
    print(f"{'轮次':<4} {'帧龄':>5}ms {header}   异常")

    for round_index in range(5):
        time.sleep(0.1)
        state = hand.state()
        if state is None:
            print(f"{round_index:<4} 暂无数据（设备还没上报过编码器帧）")
            continue
        age_ms = (time.monotonic_ns() // 1000 - state.received_at_us) // 1000
        angles = " ".join(f"{angle:7.2f}" for angle in state.joint_deg)
        faults = ""
        if state.fault_bits:
            bad = " ".join(
                f"J{i}" for i in range(exohand.kJointCount) if state.has_fault(i)
            )
            faults = f"（{bad} 异常；该路角度不可信）"
        print(f"{round_index:<4} {age_ms:5d}ms {angles}   0x{state.fault_bits:08X}{faults}")

    print("角度单位是度；各路零点没有统一基准，不要跨轴比较绝对值。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
