#!/usr/bin/env python3
# USB 相机录像示例：抓指定时长的画面，写成 AVI 视频文件。
# 用法：PYTHONPATH=build/python python3 examples/python/exo_camera_record.py
#         [设备节点，缺省取枚举到的第一个] [--seconds 5] [--out exo_camera_record.avi]
#
# 相机与 CDC 数据面是两条独立链路：本示例不打开串口。
#
# 分工口径：SDK 侧只有原始 YUYV（每像素 2 字节），不做像素转换、不做编码；
# 本示例把原始帧原样装进 AVI 容器（fourcc = YUY2），零转码、只用标准库。
# 代价是文件大：640x480@20fps 约 12 MB/s。
# 需要 MP4 时把 AVI 交给 ffmpeg 转码即可（本示例不依赖它）。

import math
import struct
import sys
import time

import exohand

import sample_args


class Options:
    def __init__(self):
        self.device = ""
        self.seconds = 5
        self.out_path = "exo_camera_record.avi"


def print_usage(program):
    print("USB 相机录像：抓取指定时长，把原始 YUYV 原样装进 AVI（零转码）")
    print(f"用法：{program} [设备节点] [--seconds 5] [--out exo_camera_record.avi]")
    print("  设备节点       第一个 /dev/... 位置参数，缺省取枚举到的第一路")
    print("  --seconds <n>  录制时长（秒，默认 5）")
    print("  --out <file>   输出 AVI 路径（默认 exo_camera_record.avi）")
    print("  -h, --help     显示本说明并退出")
    print(f"示例：{program} /dev/video0 --seconds 5 --out clip.avi")


def parse(argv):
    options = Options()
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg in ("-h", "--help"):
            print_usage(sys.argv[0])
            raise SystemExit(0)
        elif arg == "--seconds":
            if index + 1 >= len(argv):
                print("[FAIL] --seconds 需要秒数")
                return None
            index += 1
            options.seconds = sample_args.atoi(argv[index])
        elif arg == "--out":
            if index + 1 >= len(argv):
                print("[FAIL] --out 需要文件路径")
                return None
            index += 1
            options.out_path = argv[index]
        elif arg.startswith("-"):
            print(f"[FAIL] 未知选项 {arg}（支持 --seconds <n> / --out <file>）")
            return None
        elif not options.device and arg.startswith("/dev/"):
            options.device = arg
        else:
            print(f"[FAIL] 多余的位置参数 {arg}（只接受一个设备节点）")
            return None
        index += 1
    if options.seconds <= 0:
        print("[FAIL] --seconds 须为正整数")
        return None
    return options


# ---- AVI(RIFF) 写入 ----
# YUYV 的字节布局与 YUY2 一致，所以原始帧可以整块入盒，不需要任何转换。

def _wr_u16(file, value):
    file.write(struct.pack("<H", value & 0xFFFF))


def _wr_u32(file, value):
    file.write(struct.pack("<I", value & 0xFFFFFFFF))


def _wr_fourcc(file, code):
    file.write(code)


def _wr_zeros(file, count):
    file.write(b"\0" * count)


class AviWriter:
    def __init__(self):
        self.file = None
        self.width = 0
        self.height = 0
        self.frame_bytes = 0
        self.fps = 20
        self.scale = 1000  # dwRate/dwScale 保留三位小数帧率
        self.riff_size_pos = 0
        self.avih_pos = 0
        self.strh_length_pos = 0
        self.strh_rate_pos = 0
        self.movi_list_pos = 0
        self.movi_fourcc_pos = 0
        self.index = []

    def open(self, path, width, height, frame_bytes, fps):
        try:
            self.file = open(path, "wb+")
        except OSError:
            return "打不开输出文件"
        file = self.file
        self.width = width
        self.height = height
        self.frame_bytes = frame_bytes
        self.fps = fps if fps > 0 else 20

        _wr_fourcc(file, b"RIFF")
        self.riff_size_pos = file.tell()
        _wr_u32(file, 0)  # 文件总长，收尾回填
        _wr_fourcc(file, b"AVI ")

        _wr_fourcc(file, b"LIST")
        hdrl_list_pos = file.tell()
        _wr_u32(file, 0)
        _wr_fourcc(file, b"hdrl")

        _wr_fourcc(file, b"avih")
        _wr_u32(file, 56)
        self.avih_pos = file.tell()
        bytes_per_sec = self.frame_bytes * self.fps
        _wr_u32(file, 1000000 // self.fps)  # dwMicroSecPerFrame
        _wr_u32(file, bytes_per_sec)        # dwMaxBytesPerSec
        _wr_u32(file, 0)                    # dwPaddingGranularity
        _wr_u32(file, 0x10)                 # dwFlags: AVIF_HASINDEX
        _wr_u32(file, 0)                    # dwTotalFrames，收尾回填
        _wr_u32(file, 0)                    # dwInitialFrames
        _wr_u32(file, 1)                    # dwStreams
        _wr_u32(file, self.frame_bytes)     # dwSuggestedBufferSize
        _wr_u32(file, self.width)
        _wr_u32(file, self.height)
        _wr_zeros(file, 16)  # dwReserved[4]

        _wr_fourcc(file, b"LIST")
        strl_list_pos = file.tell()
        _wr_u32(file, 0)
        _wr_fourcc(file, b"strl")

        _wr_fourcc(file, b"strh")
        _wr_u32(file, 56)
        _wr_fourcc(file, b"vids")
        _wr_fourcc(file, b"YUY2")  # 原始 YUYV 的 fourcc
        _wr_u32(file, 0)           # dwFlags
        _wr_u16(file, 0)           # wPriority
        _wr_u16(file, 0)           # wLanguage
        _wr_u32(file, 0)           # dwInitialFrames
        _wr_u32(file, self.scale)              # dwScale
        self.strh_rate_pos = file.tell()
        _wr_u32(file, self.fps * self.scale)   # dwRate
        _wr_u32(file, 0)           # dwStart
        self.strh_length_pos = file.tell()
        _wr_u32(file, 0)           # dwLength，收尾回填
        _wr_u32(file, self.frame_bytes)   # dwSuggestedBufferSize
        _wr_u32(file, 0xFFFFFFFF)         # dwQuality
        _wr_u32(file, 0)                  # dwSampleSize（0 = 不定长）
        _wr_u16(file, 0)                  # rcFrame.left
        _wr_u16(file, 0)                  # rcFrame.top
        _wr_u16(file, self.width)         # rcFrame.right
        _wr_u16(file, self.height)        # rcFrame.bottom

        _wr_fourcc(file, b"strf")
        _wr_u32(file, 40)
        _wr_u32(file, 40)  # biSize
        _wr_u32(file, self.width)
        _wr_u32(file, self.height)  # 正数 = 自下而上，视频编解码器按自身约定
        _wr_u16(file, 1)            # biPlanes
        _wr_u16(file, 16)           # biBitCount：YUY2 为 16
        _wr_fourcc(file, b"YUY2")   # biCompression
        _wr_u32(file, self.frame_bytes)  # biSizeImage
        _wr_u32(file, 0)                 # biXPelsPerMeter
        _wr_u32(file, 0)                 # biYPelsPerMeter
        _wr_u32(file, 0)                 # biClrUsed
        _wr_u32(file, 0)                 # biClrImportant

        self._patch_u32(strl_list_pos, file.tell() - (strl_list_pos + 4))
        self._patch_u32(hdrl_list_pos, file.tell() - (hdrl_list_pos + 4))

        _wr_fourcc(file, b"LIST")
        self.movi_list_pos = file.tell()
        _wr_u32(file, 0)
        self.movi_fourcc_pos = file.tell()  # 索引偏移相对 'movi' fourcc 起算
        _wr_fourcc(file, b"movi")
        return ""

    def add_frame(self, data, size):
        file = self.file
        chunk_pos = file.tell()
        _wr_fourcc(file, b"00dc")
        _wr_u32(file, size)
        try:
            written = file.write(data)
        except OSError:
            return "写帧数据失败（磁盘满？）"
        if written != size:
            return "写帧数据失败（磁盘满？）"
        if size & 1:
            _wr_zeros(file, 1)  # RIFF 块按偶数字节对齐
        self.index.append((chunk_pos - self.movi_fourcc_pos, size))
        return ""

    def finish(self, measured_fps):
        file = self.file
        movi_end = file.tell()
        self._patch_u32(self.movi_list_pos, movi_end - (self.movi_list_pos + 4))

        _wr_fourcc(file, b"idx1")
        _wr_u32(file, len(self.index) * 16)
        for offset, size in self.index:
            _wr_fourcc(file, b"00dc")
            _wr_u32(file, 0x10)  # AVIIF_KEYFRAME
            _wr_u32(file, offset)
            _wr_u32(file, size)

        file_end = file.tell()
        self._patch_u32(self.riff_size_pos, file_end - (self.riff_size_pos + 4))
        self._patch_u32(self.avih_pos + 12, 0x10)  # dwFlags: AVIF_HASINDEX
        self._patch_u32(self.avih_pos + 16, len(self.index))
        self._patch_u32(self.strh_length_pos, len(self.index))

        # 设备实际帧率常常低于协商值（本机 YUYV 上限 20fps），按实测回填，
        # 否则播放速度会比真实时间快。整数 fps 会把 19.7 记成 20（慢 1.5%），
        # 所以 dwScale 取 1000、dwRate 按千分位记。
        fps = measured_fps if measured_fps > 0.0 else float(self.fps)
        rate = max(1, int(math.floor(fps * self.scale + 0.5)))
        self.fps = rate / self.scale
        microsec = int(math.floor(1e9 / rate + 0.5))
        self._patch_u32(self.avih_pos, microsec)      # dwMicroSecPerFrame
        self._patch_u32(self.strh_rate_pos, rate)     # dwRate（dwScale 见 open()）

        try:
            file.flush()
        except OSError:
            return "落盘失败（磁盘满？）"
        file.close()
        self.file = None
        return ""

    def frames(self):
        return len(self.index)

    def _patch_u32(self, position, value):
        file = self.file
        current = file.tell()
        file.seek(position)
        _wr_u32(file, value)
        file.seek(current)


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

    # 流刚起时自动曝光还在收敛，先丢几帧再开录，避免视频开头一片黑。
    frame = None
    for _ in range(3):
        try:
            taken = camera.read_frame(2000)
        except exohand.CameraException as e:
            print(f"[FAIL] 取帧中断：{e}（{sample_args.enum_name(e.code)}）")
            return 1
        if taken is not None:
            frame = taken
    if frame is None:
        print("[FAIL] 预热阶段没取到帧")
        return 1

    # 头里的尺寸 / 每帧字节数用第一帧的实测值，避免和驱动协商结果不一致。
    width = frame.width
    height = frame.height
    frame_bytes = frame.stride * height
    fps = config.fps if config.fps > 0 else 20

    writer = AviWriter()
    err = writer.open(options.out_path, width, height, frame_bytes, fps)
    if err:
        print(f"[FAIL] 建 AVI 失败：{err}")
        return 1
    print(f"       录制 {options.seconds} s，{width}x{height} YUY2，协商 {fps} fps"
          f"（收尾按实测封装），每帧 {frame_bytes} 字节 → {options.out_path}")

    start = time.monotonic()
    stop_at = start + options.seconds
    captured = 0
    while True:
        try:
            taken = camera.read_frame(500)
        except exohand.CameraException as e:
            print(f"[FAIL] 取帧中断：{e}（{sample_args.enum_name(e.code)}）")
            return 1
        if time.monotonic() >= stop_at:
            break
        if taken is None:
            continue  # 这一拍没帧：跳过，不写空帧
        frame = taken
        if frame.size != frame_bytes:
            print(f"[WARN] 第 {captured} 帧字节数 {frame.size} ≠ {frame_bytes}，按实际大小写入")
        err = writer.add_frame(frame.data, frame.size)
        if err:
            print(f"[FAIL] 写帧失败：{err}")
            return 1
        captured += 1
    elapsed = time.monotonic() - start

    if captured == 0:
        print("[FAIL] 一帧都没录到")
        return 1
    err = writer.finish(writer.frames() / elapsed)
    if err:
        print(f"[FAIL] 收尾失败：{err}")
        return 1

    print(f"[ OK ] 录到 {writer.frames()} 帧，用时 {elapsed:.2f} s，"
          f"实测 {writer.frames() / elapsed:.1f} fps，容器按 {writer.fps:.2f} fps 封装")
    print(f"[ OK ] 已写入 {options.out_path}")
    print("       说明：SDK 只交付原始 YUYV，本示例按 YUY2 原样装进 AVI（零转码、无图像库依赖）")
    print("       播放：VLC / mpv / Windows 媒体播放器可直接打开；要 MP4 交 ffmpeg 转码")
    return 0


if __name__ == "__main__":
    sys.exit(main())
