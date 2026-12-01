#!/usr/bin/env python3
# inspect_firmware_image 样例：纯本地解析并校验升级包（FPK），不连设备。
# 用法：PYTHONPATH=build/python python3 examples/python/inspect_firmware_demo.py <升级包.fpk>
#
# 校验内容：包头魔数、版本、VID/PID/BID、包体长度与 CRC32。包不合法抛
# ExoException(Error.INVALID_ARGUMENT)。升级包由固件侧提供（.fpk），本 SDK 不负责打包。

import sys

import exohand

import sample_args


def main():
    args = sample_args.parse(
        sys.argv[1:],
        "inspect_firmware_image()：本地校验升级包，打印版本与型号（不连设备）",
        extra_usage="      <升级包.fpk>  固件侧提供的升级包（本 SDK 不负责打包），必填",
        example="firmware.fpk",
    )
    if not args.positional:
        print("[FAIL] 缺少升级包路径，见 --help")
        return 2

    path = args.positional[0]
    try:
        with open(path, "rb") as stream:
            image = stream.read()
        info = exohand.ExoHand.inspect_firmware_image(image)
    except OSError as e:
        print(f"[FAIL] 打不开文件：{e}")
        return 1
    except exohand.ExoException as e:
        print(f"[FAIL] 升级包不可用（{sample_args.enum_name(e.code)}）：{e}")
        return 1

    print(f"升级包 {path}（{len(image)} 字节）")
    print(f"  固件版本   {sample_args.version_text(info.firmware_version)}")
    print(f"  硬件版本   {sample_args.version_text(info.hardware_version)}")
    print(f"  引导版本   {sample_args.version_text(info.bootloader_version)}")
    print(f"  型号       VID {info.vid:04X} / PID {info.pid:04X} / BID {info.bid:04X}")
    print(f"  工程       {info.project}")
    print(f"  下发字节   {info.payload_size}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
