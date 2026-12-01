#!/usr/bin/env python3
# camera_info 样例：读相机标识（节点名、卡名、VID/PID）。
# 用法：PYTHONPATH=build/python python3 examples/python/camera_info_demo.py [设备节点]
#
# info() 返回打开时读到的设备信息，不随取流变化。VID/PID 用来确认是不是同一个
# 相机模块；多路相机的 USB 序列号可能重复，归属只能看 USB 端口路径。

import sys

import exohand

import sample_args


def main():
    args = sample_args.parse(
        sys.argv[1:], "Camera::info()：节点名、卡名、VID/PID", example="/dev/video0"
    )
    try:
        camera = exohand.Camera.open(sample_args.resolve_camera(args))
    except exohand.CameraException as e:
        print(f"[FAIL] 打开失败（{sample_args.enum_name(e.code)}）：{e}")
        return 1
    except RuntimeError as e:
        print(f"[FAIL] {e}")
        return 1

    info = camera.info()
    print(f"节点 {info.device}")
    print(f"卡名 {info.name}")
    print(f"型号 VID {info.vid:04X} / PID {info.pid:04X}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
