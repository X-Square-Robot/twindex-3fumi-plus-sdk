#!/usr/bin/env python3
# camera_enumerate 样例：只扫描 /dev/video*，不打开取流。
# 用法：PYTHONPATH=build/python python3 examples/python/camera_enumerate_demo.py
#
# enumerate() 只返回本产品（外骨骼）相机；PC 自带摄像头等其他采集节点不列出，
# 没插相机返回空列表，不抛异常。相机走标准 UVC，内核 uvcvideo 免驱，与 CDC 串口是两条独立链路。

import sys

import exohand

import sample_args


def main():
    sample_args.parse(sys.argv[1:], "Camera::enumerate()：列出本产品（外骨骼）相机")

    cameras = exohand.Camera.enumerate()
    if not cameras:
        print(
            "未识别到本产品相机。先确认 USB 线，再用 ls /dev/video* 或 v4l2-ctl --list-devices "
            "看节点卡名是不是 SPCA2650。"
        )
        return 0

    print(f"{'节点':<14} {'卡名':<28} VID:PID")
    for camera in cameras:
        print(f"{camera.device:<14} {camera.name:<28} {camera.vid:04X}:{camera.pid:04X}")
    print(f"共 {len(cameras)} 路。同一台相机只保留可出图像的那一个节点，metadata 节点不列出。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
