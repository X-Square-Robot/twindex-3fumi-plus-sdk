#!/usr/bin/env python3
# camera_config 样例：指定请求参数打开，并打印实际生效的参数。
# 用法：PYTHONPATH=build/python python3 examples/python/camera_config_demo.py
#         [设备节点] [--width 640] [--height 480] [--fps 30] [--buffers 4]
#
# 请求值只是愿望：驱动会就近取整到支持的档位（例如 640x480 的 YUYV 常见上限是 20 fps），
# 所以必须读 config() 的实际值。缓冲数 2..8，越大越抗抖动、延迟也越大。

import sys

import exohand

import sample_args


def _to_int(text, fallback):
    try:
        value = int(text)
    except ValueError:
        return fallback
    return value if value > 0 else fallback


def main():
    args = sample_args.parse(
        sys.argv[1:],
        "Camera::config()：请求参数与驱动实际生效参数的差异",
        value_options=("--width", "--height", "--fps", "--buffers"),
        extra_usage=(
            "      --width / --height / --fps  期望分辨率与帧率（驱动可能就近取整）\n"
            "      --buffers                    mmap 缓冲数，2..8，默认 4"
        ),
        example="/dev/video0 --width 640 --height 480 --fps 30",
    )

    wanted = exohand.CameraConfig()
    wanted.width = _to_int(args.values.get("--width", "640"), wanted.width)
    wanted.height = _to_int(args.values.get("--height", "480"), wanted.height)
    wanted.fps = _to_int(args.values.get("--fps", "30"), wanted.fps)
    wanted.buffer_count = _to_int(args.values.get("--buffers", "4"), wanted.buffer_count)
    print(
        f"请求 {wanted.width}x{wanted.height} @{wanted.fps} fps / {wanted.buffer_count} 缓冲"
    )

    try:
        camera = exohand.Camera.open(sample_args.resolve_camera(args), wanted)
    except exohand.CameraException as e:
        print(f"[FAIL] 打开失败（{sample_args.enum_name(e.code)}）：{e}")
        return 1
    except RuntimeError as e:
        print(f"[FAIL] {e}")
        return 1

    actual = camera.config()
    print(
        f"生效 {actual.width}x{actual.height} @{actual.fps} fps / "
        f"{actual.buffer_count} 缓冲 on {camera.info().device}"
    )
    if (
        actual.width != wanted.width
        or actual.height != wanted.height
        or actual.fps != wanted.fps
    ):
        print("注意：驱动就近取整了，请以“生效”一行为准。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
