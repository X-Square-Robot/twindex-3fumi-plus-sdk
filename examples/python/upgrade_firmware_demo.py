#!/usr/bin/env python3
# upgrade_firmware 样例：把升级包写进设备，重启后核对版本。
# 用法：PYTHONPATH=build/python python3 examples/python/upgrade_firmware_demo.py
#         <升级包.fpk> [串口] --yes [--allow-downgrade]
#
# 不加 --yes 只做本地校验并打印计划，不写设备——升级期间独占端口、不能断电，
# 所以样例默认不动硬件。加 --yes 才真正写入：
#   本地校验 → 打开串口 → 读当前版本 → 擦除/写入/校验/等重启 → 复查新版本
# 结论为 UNVERIFIED 表示设备可能已在新固件上运行，**不要自动重试**。

import sys

import exohand

import sample_args


def main():
    args = sample_args.parse(
        sys.argv[1:],
        "upgrade_firmware()：校验升级包并写入设备（需 --yes 才动硬件）",
        bool_flags=("--yes", "--allow-downgrade"),
        extra_usage=(
            "      <升级包.fpk>      固件侧提供的升级包，必填\n"
            "      --yes             确认写入设备（不加只做本地校验）\n"
            "      --allow-downgrade 允许写入比设备当前更低的版本（默认拒绝）"
        ),
        example="firmware.fpk --yes",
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

    print(f"升级包 {path}")
    print(
        f"  固件版本 {sample_args.version_text(info.firmware_version)}"
        f" / 硬件版本 {sample_args.version_text(info.hardware_version)}"
        f" / 型号 PID {info.pid:04X} / 下发 {info.payload_size} 字节"
    )

    if "--yes" not in args.flags:
        print("[..] 未加 --yes：只校验，不写设备。确认无误后加 --yes 重跑。")
        return 0

    def on_progress(progress):
        if progress.stage == exohand.UpgradeStage.WAITING_REBOOT:
            # 这一行比上一行进度短，末尾补空格盖掉残留（\r 不会擦除旧内容）。
            print(f"\r{progress.stage} 等待设备重启…                    ", end="", flush=True)
        elif progress.bytes_total:
            percent = 100.0 * progress.bytes_done / progress.bytes_total
            print(
                f"\r{progress.stage} {percent:6.1f}%  "
                f"({progress.bytes_done}/{progress.bytes_total})",
                end="",
                flush=True,
            )

    try:
        hand = sample_args.open_hand(args)
        before = hand.device()
        if before.version is not None:
            side = sample_args.SIDE_TEXT.get(before.side, before.side)
            print(
                f"设备当前固件 {sample_args.version_text(before.version.firmware)}（{side}）"
            )
        else:
            print("设备当前固件未知（版本查询失败，不影响升级）")

        options = exohand.UpgradeOptions()
        options.allow_downgrade = "--allow-downgrade" in args.flags
        options.on_progress = on_progress

        result = hand.upgrade_firmware(image, options)
        print()
        message = f"，{result.message}" if result.message else ""
        print(f"结论：{result.status}{message}")
        if result.status != exohand.UpgradeStatus.OK:
            print(f"设备状态码：{result.device_status_code}（失败可重来；UNVERIFIED 切勿自动重试）")
            return 1

        after = hand.device()  # 升级成功后缓存被清，会重新查一次版本
        if after.version is not None:
            print(f"设备现在的固件 {sample_args.version_text(after.version.firmware)}")
    except exohand.ExoException as e:
        print(f"\n[FAIL] {e}")
        return 1
    except RuntimeError as e:
        print(f"\n[FAIL] {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
