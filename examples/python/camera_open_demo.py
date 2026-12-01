#!/usr/bin/env python3
# camera_open 样例：打开相机并启动取流（默认 640x480@30，协商 YUYV）。
# 用法：PYTHONPATH=build/python python3 examples/python/camera_open_demo.py [设备节点]
#
# open() 会真正启动取流：成功后驱动开始往缓冲里写帧，直到对象释放才停下。
# 不给设备节点时取枚举到的第一路。驱动可能就近取整宽高/帧率，实际值见 config()。
# 打开失败（节点不存在、被占用、不支持 YUYV）抛 CameraException；e.code 取 CameraError。

import sys

import exohand

import sample_args


def main():
    args = sample_args.parse(
        sys.argv[1:], "Camera::open()：打开相机并启动取流（协商 YUYV）",
        example="/dev/video0",
    )
    try:
        device = sample_args.resolve_camera(args)
        print(f"[..] 准备打开 {device}")
        camera = exohand.Camera.open(device)
    except exohand.CameraException as e:
        print(f"[FAIL] 打开失败（{sample_args.enum_name(e.code)}）：{e}")
        return 1
    except RuntimeError as e:
        print(f"[FAIL] {e}")
        return 1

    info = camera.info()
    print(f"[OK] {info.device}（{info.name}）已开始取流")
    del camera  # 释放即停流并关闭；取帧用 camera_read_frame_demo.py
    print("     对象释放即停流并关闭；取帧用 read_frame 样例")
    return 0


if __name__ == "__main__":
    sys.exit(main())
