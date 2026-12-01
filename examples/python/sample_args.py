"""接口样例公共参数：设备节点 + 打开方式，各样例只描述自己独有的选项。

位置参数中第一个形如 /dev/... 的当作设备节点（串口 /dev/ttyACM0 或相机
/dev/video0）；不给时串口样例要求恰好枚举到一台设备，相机样例取第一路。
其余位置参数留在 args.positional 里，由样例自己解释。

用法：
    args = sample_args.parse(sys.argv[1:], "一句话说明这个样例做什么")
    hand = sample_args.open_hand(args)      # 抛 exohand.ExoException
"""

import sys

import exohand

SIDE_TEXT = {
    exohand.Side.Left: "left",
    exohand.Side.Right: "right",
    exohand.Side.Unknown: "unknown",
}


class Args:
    def __init__(self):
        self.device = ""
        self.no_dtr = False
        self.positional = []
        self.values = {}
        self.flags = set()


def _print_usage(program, summary, value_options, bool_flags, extra_usage, example):
    print(summary)
    print(f"用法：{program} [设备节点] [--no-dtr]" + (" ..." if extra_usage else ""))
    if extra_usage:
        print(extra_usage)
    print("  设备节点        第一个 /dev/... 位置参数（串口 /dev/ttyACM0 或相机 /dev/video0）")
    print("  --no-dtr        仅串口样例有效：打开后不置 DTR（pty 假设备用）")
    if not extra_usage:
        for option in value_options:
            print(f"  {option:<15} 带值选项")
        for option in bool_flags:
            print(f"  {option:<15} 无值开关")
    print("  -h, --help      显示本说明并退出")
    print(f"示例：{program}" + (f" {example}" if example else ""))


def parse(argv, summary, value_options=(), bool_flags=(), extra_usage="", example=""):
    """返回 Args；参数错误打印原因后抛 SystemExit(2)，-h 抛 SystemExit(0)。"""
    args = Args()
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("-h", "--help"):
            _print_usage(sys.argv[0], summary, value_options, bool_flags, extra_usage, example)
            raise SystemExit(0)
        if arg == "--no-dtr":
            args.no_dtr = True
        elif arg in bool_flags:
            args.flags.add(arg)
        elif arg in value_options:
            if i + 1 >= len(argv):
                print(f"[FAIL] {arg} 需要一个值")
                raise SystemExit(2)
            args.values[arg] = argv[i + 1]
            i += 1
        elif arg.startswith("-") and arg != "-":
            print(f"[FAIL] 未知选项 {arg}（见 --help）")
            raise SystemExit(2)
        elif not args.device and arg.startswith("/dev/"):
            args.device = arg
        else:
            args.positional.append(arg)
        i += 1
    return args


def resolve_port(args):
    if args.device:
        return args.device
    devices = exohand.ExoHand.enumerate()
    if not devices:
        raise RuntimeError("未发现外骨骼设备（VID 0483 / PID D301 左 或 D302 右）")
    if len(devices) > 1:
        lines = "\n".join(
            f"  {d.tty_path} {SIDE_TEXT.get(d.side, d.side)}" for d in devices
        )
        raise RuntimeError("枚举到多台设备，请显式指定串口：\n" + lines)
    return devices[0].tty_path


def open_hand(args):
    options = exohand.OpenOptions()
    options.assert_dtr = not args.no_dtr
    return exohand.ExoHand.open(resolve_port(args), options)


def resolve_camera(args):
    if args.device:
        return args.device
    cameras = exohand.Camera.enumerate()
    if not cameras:
        raise RuntimeError("未识别到本产品相机（检查相机是否插好，或用 ls /dev/video* 确认卡名是不是 SPCA2650）")
    return cameras[0].device


def version_text(version):
    """版本号按字节拆开打印，比裸十进制好读（436864000 = 1A.0A.04.00）。"""
    return "%02X.%02X.%02X.%02X" % (
        (version >> 24) & 0xFF,
        (version >> 16) & 0xFF,
        (version >> 8) & 0xFF,
        version & 0xFF,
    )


def enum_name(value):
    """pybind11 枚举优先取 .name（打印成 INVALID_ARGUMENT 而不是 Error.InvalidArgument）。"""
    return getattr(value, "name", str(value))


def atoi(text):
    """模拟 C 的 atoi：可选符号 + 前导数字，没有数字得 0（与 C++ 样例的容错一致）。"""
    text = text.lstrip()
    sign = 1
    if text[:1] in ("+", "-"):
        sign = -1 if text[0] == "-" else 1
        text = text[1:]
    digits = ""
    for ch in text:
        if "0" <= ch <= "9":
            digits += ch
        else:
            break
    return sign * int(digits) if digits else 0
