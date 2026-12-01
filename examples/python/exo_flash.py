#!/usr/bin/env python3
# 外骨骼固件升级样例：先校验升级包，确认后写入设备。
#
#   PYTHONPATH=build/python python3 examples/python/exo_flash.py hand.fpk
#   PYTHONPATH=build/python python3 examples/python/exo_flash.py hand.fpk --inspect-only
#   PYTHONPATH=build/python python3 examples/python/exo_flash.py hand.fpk --port /dev/ttyACM0
#   PYTHONPATH=build/python python3 examples/python/exo_flash.py hand.fpk --yes
#   PYTHONPATH=build/python python3 examples/python/exo_flash.py hand.fpk --allow-downgrade
#   PYTHONPATH=build/python python3 examples/python/exo_flash.py hand.fpk --port /dev/pts/3 --no-dtr

import sys

import exohand

import sample_args


def print_usage(program):
    print("外骨骼固件升级：先校验升级包，确认后写入设备")
    print(f"用法：{program} <升级包.fpk> [--port <串口>] [--inspect-only] [--yes]")
    print("          [--allow-downgrade] [--allow-mismatch] [--no-dtr]")
    print("  <升级包.fpk>       固件侧提供的升级包，必填")
    print("  --port <串口>      指定串口，缺省要求恰好枚举到一台设备")
    print("  --inspect-only     只打印包信息，不连设备")
    print("  --yes              跳过写入前的 [y/N] 确认")
    print("  --allow-downgrade  允许写入比设备当前更低的版本")
    print("  --allow-mismatch   允许写入硬件型号与设备不一致的包")
    print("  --no-dtr           打开后不置 DTR（pty 等假设备用）")
    print("  -h, --help         显示本说明并退出")
    print(f"示例：{program} firmware.fpk --port /dev/ttyACM0")


def print_package(info):
    print("升级包：")
    print(f"  固件版本   {sample_args.version_text(info.firmware_version)}")
    print(f"  硬件版本   {sample_args.version_text(info.hardware_version)}")
    print(f"  引导版本   {sample_args.version_text(info.bootloader_version)}")
    print(f"  型号       VID {info.vid:04X} / PID {info.pid:04X} / BID {info.bid:04X}")
    print(f"  工程       {info.project}")
    print(f"  下发字节   {info.payload_size}")


def main():
    image_path = ""
    port = ""
    inspect_only = False
    assume_yes = False
    assert_dtr = True
    options = exohand.UpgradeOptions()

    index = 1
    while index < len(sys.argv):
        arg = sys.argv[index]
        if arg == "--port" and index + 1 < len(sys.argv):
            index += 1
            port = sys.argv[index]
        elif arg == "--inspect-only":
            inspect_only = True
        elif arg == "--yes":
            assume_yes = True
        elif arg == "--allow-downgrade":
            options.allow_downgrade = True
        elif arg == "--allow-mismatch":
            options.allow_hardware_mismatch = True
        elif arg == "--no-dtr":
            assert_dtr = False
        elif arg in ("-h", "--help"):
            print_usage(sys.argv[0])
            return 0
        elif arg.startswith("-"):
            print(f"未知参数：{arg}", file=sys.stderr)
            return 2
        elif not image_path:
            image_path = arg
        else:
            print(f"只接受一个升级包：{arg}", file=sys.stderr)
            return 2
        index += 1
    if not image_path:
        print("缺少升级包路径，见 --help", file=sys.stderr)
        return 2

    try:
        with open(image_path, "rb") as stream:
            image = stream.read()
        info = exohand.ExoHand.inspect_firmware_image(image)
    except exohand.ExoException as e:
        print(f"升级包不可用：{e}", file=sys.stderr)
        return 1
    except OSError as e:
        print(f"{e}", file=sys.stderr)
        return 1
    print_package(info)
    if inspect_only:
        return 0

    if not port:
        devices = exohand.ExoHand.enumerate()
        if not devices:
            print("未发现外骨骼设备（VID 0483 / PID D301 左 或 D302 右）", file=sys.stderr)
            return 1
        if len(devices) > 1:
            print("发现多台设备，请用 --port 指定：", file=sys.stderr)
            for device in devices:
                side = sample_args.SIDE_TEXT.get(device.side, device.side)
                print(f"  {device.tty_path} {side}", file=sys.stderr)
            return 2
        port = devices[0].tty_path

    if not assume_yes:
        print(f"\n即将把上述固件写入 {port}，升级期间不要断电或拔线。继续？[y/N] ",
              end="", flush=True)
        try:
            answer = sys.stdin.readline()
        except KeyboardInterrupt:
            answer = ""
        if not answer or answer[0] not in ("y", "Y"):
            print("已取消")
            return 0

    try:
        open_options = exohand.OpenOptions()
        open_options.assert_dtr = assert_dtr
        hand = exohand.ExoHand.open(port, open_options)

        before = hand.device()
        if before.version is not None:
            side = sample_args.SIDE_TEXT.get(before.side, before.side)
            print(f"设备当前固件 {sample_args.version_text(before.version.firmware)}（{side}）")
        else:
            print("设备当前固件未知（版本查询失败，不影响升级）")

        def on_progress(progress):
            ratio = 0.0 if not progress.bytes_total else (
                100.0 * progress.bytes_done / progress.bytes_total
            )
            print(f"\r{str(progress.stage):<14} {ratio:6.1f}%  "
                  f"({progress.bytes_done}/{progress.bytes_total})", end="", flush=True)
            if progress.stage == exohand.UpgradeStage.WAITING_REBOOT:
                print()

        options.on_progress = on_progress
        result = hand.upgrade_firmware(image, options)
        message = f"，{result.message}" if result.message else ""
        print(f"结论：{result.status}{message}")
        if result.status == exohand.UpgradeStatus.REJECTED:
            print(f"设备状态码：{result.device_status_code}")

        if result.status == exohand.UpgradeStatus.OK:
            after = hand.device()
            if after.version is not None:
                print(f"设备现在的固件 {sample_args.version_text(after.version.firmware)}")
            return 0
        if result.status == exohand.UpgradeStatus.UNVERIFIED:
            print("未能确认结果：设备可能已在新固件上运行，请先重连读版本，"
                  "不要直接重试升级", file=sys.stderr)
            return 3
        return 1
    except exohand.ExoException as e:
        print(f"错误（{sample_args.enum_name(e.code)}）：{e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
