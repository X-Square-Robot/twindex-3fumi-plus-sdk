#!/usr/bin/env python3
# USB 相机取图示例：枚举 → 打开 → 连续取帧 → 统计帧率，可选落盘灰度 PGM。
# 用法：PYTHONPATH=build/python python3 examples/python/exo_camera.py
#         [设备节点，缺省取枚举到的第一个] [帧数，默认 30] [--save out.pgm]
#
# 相机与 CDC 数据面是两条独立链路：本示例不打开串口。
# 帧数据为 YUYV（每像素 2 字节）；--save 只把 Y 分量写成 PGM（8 bit 灰度），
# 便于肉眼确认画面是否正常，不需要额外图像库。
# 无相机时先看枚举结果：如果为空，检查 USB 线是否插好、ls /dev/video* 是否有节点。

import sys
import time

import exohand

import sample_args


class Options:
    def __init__(self):
        self.device = ""
        self.frames = 30
        self.save_path = ""


def print_usage(program):
    print("USB 相机取图：枚举 → 打开 → 连续取帧 → 统计帧率（可选落盘灰度 PGM）")
    print(f"用法：{program} [设备节点] [帧数] [--save out.pgm]")
    print("  设备节点       第一个 /dev/... 位置参数，缺省取枚举到的第一路")
    print("  帧数           取多少帧，默认 30")
    print("  --save <file>  把最后一帧的 Y 分量写成 PGM（8 bit 灰度）")
    print("  -h, --help     显示本说明并退出")
    print(f"示例：{program} /dev/video0 30 --save frame.pgm")


def parse(argv):
    options = Options()
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg in ("-h", "--help"):
            print_usage(sys.argv[0])
            raise SystemExit(0)
        elif arg == "--save":
            if index + 1 >= len(argv):
                print("[FAIL] --save 需要文件路径")
                return None
            index += 1
            options.save_path = argv[index]
        elif arg.startswith("-"):
            print(f"[FAIL] 未知选项 {arg}（支持 --save <file>）")
            return None
        elif not options.device and arg.startswith("/dev/"):
            options.device = arg
        else:
            options.frames = sample_args.atoi(arg)
        index += 1
    if options.frames <= 0:
        print("[FAIL] 帧数须为正整数")
        return None
    return options


# PGM(P5) 只存 Y 分量：YUYV 里 Y 在每个像素对的首字节（偶数字节）。
def save_gray_pgm(path, frame):
    try:
        file = open(path, "wb")
    except OSError:
        print(f"[FAIL] 打不开 {path} 写图")
        return False
    with file:
        file.write(f"P5\n{frame.width} {frame.height}\n255\n".encode("ascii"))
        data = frame.data
        for y in range(frame.height):
            start = y * frame.stride
            file.write(data[start : start + frame.width * 2 : 2])
    return True


def main():
    options = parse(sys.argv[1:])
    if options is None:
        return 1

    try:
        devices = exohand.Camera.enumerate()
    except exohand.CameraException as e:
        print(f"[FAIL] 枚举失败：{e}")
        return 1
    print(f"枚举到 {len(devices)} 路本产品相机：")
    for info in devices:
        print(f'  {info.device}  "{info.name}"  {info.vid:04x}:{info.pid:04x}')
    if not devices:
        print(
            "[FAIL] 未识别到本产品相机（Type-C 没插？驱动未加载？如已插好，用 ls /dev/video* 或 "
            "v4l2-ctl --list-devices 确认卡名是不是 SPCA2650）"
        )
        return 1
    if not options.device:
        options.device = devices[0].device

    try:
        camera = exohand.Camera.open(options.device)
    except exohand.CameraException as e:
        print(f"[FAIL] 打开 {options.device}：{e}（{sample_args.enum_name(e.code)}）")
        return 1
    info = camera.info()
    config = camera.config()
    print(f"[ OK ] 已打开 {info.device}（{info.name}），生效参数 {config.width}x{config.height} "
          f"YUYV，缓冲 {config.buffer_count}")

    got = 0
    last = None
    start = time.monotonic()
    for i in range(options.frames):
        try:
            frame = camera.read_frame(2000)
        except exohand.CameraException as e:
            print(f"[FAIL] 取帧中断：{e}（{sample_args.enum_name(e.code)}）")
            return 1
        if frame is None:
            print(f"[WARN] 第 {i} 帧超时（相机无输出）")
            continue
        if i < 3:
            print(f"       帧 {i}：{frame.size} 字节，stride={frame.stride}，"
                  f"ts={frame.timestamp_us} us")
        last = frame
        got += 1
    elapsed = time.monotonic() - start
    if got == 0:
        print("[FAIL] 一帧都没取到")
        return 1
    print(f"[ OK ] 取到 {got}/{options.frames} 帧，用时 {elapsed:.2f} s，"
          f"实测 {got / elapsed:.1f} fps")

    if options.save_path:
        if not save_gray_pgm(options.save_path, last):
            return 1
        print(f"[ OK ] 最后一帧的灰度分量已写入 {options.save_path}"
              f"（{last.width}x{last.height} PGM）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
