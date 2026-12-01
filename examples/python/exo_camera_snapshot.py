#!/usr/bin/env python3
# USB 相机单帧抓拍示例：SDK 交付原始 YUYV，本示例转 RGB 并编码成 PNG。
# 用法：PYTHONPATH=build/python python3 examples/python/exo_camera_snapshot.py
#         [设备节点，缺省取枚举到的第一个] [--png out.png] [--warmup 3]
#
# 相机与 CDC 数据面是两条独立链路：本示例不打开串口。
#
# 分工口径：SDK 侧只有原始 YUYV（每像素 2 字节，色度两像素共用），不做像素转换、
# 不带图像编码依赖；转换与编码都是上层的事。本示例只用标准库 zlib + struct，
# 自己拼 PNG 容器；需要 JPEG 时在上层另接编码库。

import os
import struct
import sys
import time
import zlib

import exohand

import sample_args


class Options:
    def __init__(self):
        self.device = ""
        self.png_path = "exo_camera_snapshot.png"
        self.warmup = 3


def print_usage(program):
    print("USB 相机单帧抓拍：SDK 出原始 YUYV，本样例转 RGB 并编码成 PNG")
    print(f"用法：{program} [设备节点] [--png out.png] [--warmup 3]")
    print("  设备节点       第一个 /dev/... 位置参数，缺省取枚举到的第一路")
    print("  --png <file>   输出 PNG 路径（默认 exo_camera_snapshot.png）")
    print("  --warmup <n>   抓图前丢弃的帧数（默认 3，让曝光/白平衡收敛）")
    print("  -h, --help     显示本说明并退出")
    print(f"示例：{program} /dev/video0 --png shot.png --warmup 3")


def parse(argv):
    options = Options()
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg in ("-h", "--help"):
            print_usage(sys.argv[0])
            raise SystemExit(0)
        elif arg == "--png":
            if index + 1 >= len(argv):
                print("[FAIL] --png 需要文件路径")
                return None
            index += 1
            options.png_path = argv[index]
        elif arg == "--warmup":
            if index + 1 >= len(argv):
                print("[FAIL] --warmup 需要帧数")
                return None
            index += 1
            options.warmup = sample_args.atoi(argv[index])
        elif arg.startswith("-"):
            print(f"[FAIL] 未知选项 {arg}（支持 --png <file> / --warmup <n>）")
            return None
        elif not options.device and arg.startswith("/dev/"):
            options.device = arg
        else:
            print(f"[FAIL] 多余的位置参数 {arg}（只接受一个设备节点）")
            return None
        index += 1
    if options.warmup < 0:
        print("[FAIL] --warmup 不能为负数")
        return None
    return options


def _clamp_u8(value):
    if value < 0.0:
        return 0
    if value > 255.0:
        return 255
    return int(value + 0.5)


# YUYV(YUY2) -> RGB。每 4 字节一组 = Y0 U Y1 V，两个相邻像素共用一份色度，
# 因此不需要上采样。色彩矩阵按 BT.601（640x480 这一档的 UVC 惯例）；严格管线还应
# 读设备的 ycbcr_enc / quantization，按 BT.709 或受限范围换算。
def yuyv_to_rgb(frame):
    width = frame.width
    height = frame.height
    stride = frame.stride
    data = frame.data
    rgb = bytearray(width * height * 3)
    clamp = _clamp_u8
    dst = 0
    for y in range(height):
        pos = y * stride
        for _ in range(width // 2):
            y0 = data[pos]
            u = data[pos + 1] - 128.0
            y1 = data[pos + 2]
            v = data[pos + 3] - 128.0
            r = 1.402 * v
            g = -0.34414 * u - 0.71414 * v
            b = 1.772 * u
            rgb[dst] = clamp(y0 + r)
            rgb[dst + 1] = clamp(y0 + g)
            rgb[dst + 2] = clamp(y0 + b)
            rgb[dst + 3] = clamp(y1 + r)
            rgb[dst + 4] = clamp(y1 + g)
            rgb[dst + 5] = clamp(y1 + b)
            dst += 6
            pos += 4
    return rgb


def _put_be32(out, value):
    out += struct.pack(">I", value & 0xFFFFFFFF)


def _put_chunk(png, chunk_type, data):
    _put_be32(png, len(data))
    crc_start = len(png)
    png += chunk_type
    png += data
    png += struct.pack(">I", zlib.crc32(png[crc_start:]) & 0xFFFFFFFF)


# 手写 PNG 容器：8 bit 真彩色（RGB，color type 2），每行 filter=0，IDAT 走 zlib。
def write_png(path, rgb, width, height):
    row_bytes = width * 3
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter type: None
        raw += rgb[y * row_bytes : (y + 1) * row_bytes]
    packed = zlib.compress(bytes(raw), zlib.Z_DEFAULT_COMPRESSION)

    png = bytearray(b"\x89PNG\r\n\x1a\n")
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    _put_chunk(png, b"IHDR", ihdr)
    _put_chunk(png, b"IDAT", packed)
    _put_chunk(png, b"IEND", b"")

    try:
        file = open(path, "wb")
    except OSError:
        return False, "打不开输出文件"
    try:
        with file:
            written = file.write(png)
    except OSError:
        return False, "写入不完整"
    if written != len(png):
        return False, "写入不完整"
    return True, ""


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
    print(f"[ OK ] 已打开 {info.device}（{info.name}），生效参数 {config.width}x{config.height} YUYV")
    if config.width % 2 != 0:
        print(f"[FAIL] 生效宽度 {config.width} 为奇数，YUYV 按像素对解析不支持")
        return 1

    # 开头几帧的自动曝光 / 白平衡还在收敛，先丢弃再抓图。
    frame = None
    for i in range(options.warmup):
        try:
            taken = camera.read_frame(2000)
        except exohand.CameraException as e:
            print(f"[FAIL] 取帧中断：{e}（{sample_args.enum_name(e.code)}）")
            return 1
        if taken is None:
            print(f"[WARN] 预热第 {i} 帧超时")
        else:
            frame = taken
    deadline = time.monotonic() + 5.0
    while frame is None and time.monotonic() < deadline:
        try:
            frame = camera.read_frame(2000)
        except exohand.CameraException as e:
            print(f"[FAIL] 取帧中断：{e}（{sample_args.enum_name(e.code)}）")
            return 1
    if frame is None:
        print("[FAIL] 5s 内没取到帧")
        return 1

    # Python 侧 frame.data 是 bytes 拷贝，转换不占用内部缓冲，先算后打印。
    conv_start = time.monotonic()
    rgb = yuyv_to_rgb(frame)
    conv_ms = (time.monotonic() - conv_start) * 1000.0
    width = frame.width
    height = frame.height
    stride = frame.stride
    raw_size = frame.size
    timestamp_us = frame.timestamp_us
    frame = None

    print(f"       帧 {width}x{height} stride={stride} 原始 {raw_size} 字节，ts={timestamp_us} us")
    print(f"       YUYV -> RGB 转换 {conv_ms:.1f} ms")

    png_start = time.monotonic()
    ok, err = write_png(options.png_path, rgb, width, height)
    if not ok:
        print(f"[FAIL] 写 PNG 失败：{err}")
        return 1
    png_ms = (time.monotonic() - png_start) * 1000.0

    try:
        size = os.path.getsize(options.png_path)
    except OSError:
        print("[WARN] PNG 已写入但读不到文件大小")
        size = 0
    print(f"[ OK ] PNG  {options.png_path}  {size} 字节（{png_ms:.1f} ms）")
    print("       说明：SDK 只交付原始像素，转换与编码在上层完成（本示例只用 zlib）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
