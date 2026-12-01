#!/usr/bin/env python3
# camera_read_frame 样例：取一帧原始 YUYV，打印元数据与亮度统计。
# 用法：PYTHONPATH=build/python python3 examples/python/camera_read_frame_demo.py
#         [设备节点] [--timeout 1000]
#
# read_frame() 阻塞至多 timeout 毫秒：返回 None 表示这段时间没有新帧（不是错误），
# 设备侧出错才抛 CameraException。SDK 只给原始 YUYV（每像素 2 字节），不解码、
# 不转格式；Python 侧 frame.data 是拷贝出来的 bytes，可以放心跨帧持有
# （C++ 侧才是指向内部缓冲的指针）。
# 这里只统计 Y 分量的最小/最大/均值，用来看画面是否正常（全 0 = 全黑、全 255 = 过曝）。

import sys

import exohand

import sample_args


def main():
    args = sample_args.parse(
        sys.argv[1:],
        "Camera::read_frame()：取一帧 YUYV，打印元数据与亮度统计",
        value_options=("--timeout",),
        extra_usage="      --timeout <ms>  等待新帧的上限，默认 1000；超时返回 None",
        example="/dev/video0 --timeout 1000",
    )
    try:
        timeout_ms = int(args.values.get("--timeout", "1000"))
    except ValueError:
        print("[FAIL] --timeout 需要整数毫秒")
        return 2

    try:
        camera = exohand.Camera.open(sample_args.resolve_camera(args))
    except exohand.CameraException as e:
        print(f"[FAIL] 打开失败（{sample_args.enum_name(e.code)}）：{e}")
        return 1
    except RuntimeError as e:
        print(f"[FAIL] {e}")
        return 1

    try:
        frame = camera.read_frame(timeout_ms)
    except exohand.CameraException as e:
        print(f"[FAIL] 取帧失败（{sample_args.enum_name(e.code)}）：{e}")
        return 1
    if frame is None:
        print(f"[FAIL] {timeout_ms} ms 内没有新帧（相机已停流或被抢走）")
        return 1

    print(
        f"帧 {frame.width}x{frame.height}  stride={frame.stride}  size={frame.size}  "
        f"timestamp={frame.timestamp_us}us"
    )
    print("格式 YUYV（Y0 U Y1 V 交错）；Python 侧 data 是 bytes 拷贝，可跨帧持有")

    # Y 分量在每 2 字节的第 0 个。
    data = frame.data
    ys = data[0 : len(data) : 2]
    if ys:
        print(
            f"亮度 Y: min={min(ys)} max={max(ys)} mean={sum(ys) / len(ys):.1f}"
            "（全 0 全黑 / 全 255 过曝）"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
