# 外骨骼 SDK 开发者指南

## 关于本文

本文提供了 Linux x86_64 主机下接入外骨骼与 USB 相机的 SDK 接口和示例说明：覆盖 SDK 安装、硬件连接、样例与逐接口详解（附录 A），目前只提供 Python 接口。

---

## 0. 快速开始

开工前确认四项（判据与细节见 §1.1、§1.2）：

- **环境要求**：Linux x86_64，Python 3.8 及以上（任一 3.x 共用同一个 wheel），`python3 -m venv` 可用；串口免 sudo 的 udev 规则只需装一次（§1.2 第 3 步）
- **通信协议**：外骨骼走 USB CDC（虚拟串口，`/dev/ttyACM*`），相机走 USB UVC（`/dev/videoN`），都是一根 USB 线直插主机、单个 wheel 同时覆盖；接线与判读见 §2
- **依赖**：无第三方 Python 依赖；原生库只链接系统标准库（libstdc++、libc），不用额外安装运行时库
- **安装**：离线装单个 wheel（`--no-index --no-deps`），完整说明见 §1.2

命令都在 wheel 所在目录（`<交付目录>`）运行，样例用 `实际路径/` 占位。

```bash
# 进入 wheel 文件所在目录（样例路径按实际替换）
cd <交付目录>
# 需要 3.8 及以上；同一份 wheel 通用于所有 3.x
python3 -V
# 建独立虚拟环境，不碰系统 Python
python3 -m venv .venv

# 离线安装 SDK：--no-index 不联网、--no-deps 不解析依赖
.venv/bin/python -m pip install --no-index --no-deps \
    exohand_sdk-1.1.1-py3-none-linux_x86_64.whl

# 只读枚举：只读 sysfs，不打开串口
.venv/bin/python 实际路径/enumerate_demo.py
```

---

## 1. SDK 安装

### 1.1 前置条件

| 项 | 要求 | 不满足时 |
|---|---|---|
| 系统 | Linux **x86_64** | Windows / ARM 不在本包范围，需交叉构建 |
| Python | 3.8 及以上任一 3.x；包是 `py3-none-linux_x86_64` 通用 wheel，不按解释器次版本出包 | 低于 3.8 时装不上（包声明 `Requires-Python: >=3.8`）；换一个 3.8+ 的解释器 |
| venv 模块 | `python3.X -m venv` 可用（X 同所选解释器） | `sudo apt install python3.X-venv` |
| sudo | 装 wheel、跑样例都不用；写 **外骨骼 udev 规则** 要用（§1.2 第 3 步） | 没有 sudo 时先只装包，串口节点此时需 root 或 `dialout` 组才能打开 |

### 1.2 安装（四步）

**第 1 步：建虚拟环境**（不碰系统 Python）

```bash
# 进入 wheel 文件所在目录
cd <交付目录>
# 确认是 3.8 及以上
python3 -V
# 建虚拟环境（路径也可换成任意可写目录）
python3 -m venv .venv
```

要指定解释器就换成 `python3.10 -m venv .venv` / `python3.12 -m venv .venv`；`.venv` 也可换成任意可写路径（如 `~/proj/.venv`），下文统一写作 `.venv`；`.venv` 绑定建它时的解释器，换 Python 版本要另建一个环境，不能复用。

**第 2 步：装 wheel**

```bash
# --no-index 只从本地文件装、--no-deps 不解析依赖、--upgrade 覆盖已装的旧版本
.venv/bin/python -m pip install --no-index --no-deps --upgrade \
    exohand_sdk-1.1.1-py3-none-linux_x86_64.whl
```

**第 3 步：串口免 sudo**（一次性；需要 sudo）

`/dev/ttyACM*` 默认只有 root 与 `dialout` 组成员能读写，未装规则时普通用户打开会报 EACCES。

```bash
# 写入串口权限规则：PID d301 / d302 各一条，TAG+="uaccess" 交给 seat 转成 ACL
sudo tee /etc/udev/rules.d/70-exohand.rules >/dev/null <<'EOF'
SUBSYSTEM=="tty", ATTRS{idVendor}=="0483", ATTRS{idProduct}=="d301", TAG+="uaccess"
SUBSYSTEM=="tty", ATTRS{idVendor}=="0483", ATTRS{idProduct}=="d302", TAG+="uaccess"
EOF

# 重新加载规则文件
sudo udevadm control --reload-rules
# 对已插着的 tty 设备重放一次 add 事件，不必拔插
sudo udevadm trigger --action=add --subsystem-match=tty
# 等 udev 处理完，返回即权限已落好
sudo udevadm settle --timeout=3
```

- **为什么编号是 `70`**：udev 按文件名顺序执行规则。`uaccess` 只是一个标签，要靠 systemd 自带的 seat 规则（`71-seat.rules`、`73-seat-late.rules`）把它转成当前登录用户的 ACL 权限，所以本规则的文件名必须排在它们之前。个别发行版改过这两个文件的编号：可先 `ls /usr/lib/udev/rules.d/*seat*`（老发行版在 `/lib/udev/rules.d`）核对，编号仍是 `71` / `73` 时上面的命令不用改，否则把 `70` 换成更小的数字。
- **什么时候不适用**：非 systemd 系统（Alpine、Buildroot），或远程 SSH / 没有图形会话（拿不到本地 seat）时，`uaccess` 不生效。改用 `sudo usermod -aG dialout $USER` 后完整注销重登；`dialout` 是 Linux 给串口设备的预设用户组，加入后可免 sudo 读写 `/dev/ttyACM*`。
- **撤销**：`sudo rm /etc/udev/rules.d/70-exohand.rules && sudo udevadm control --reload-rules`。

**第 4 步：自检**

```bash
# 打印 SDK 运行时版本，期望 1.1.1
.venv/bin/python -c 'import exohand; print(exohand.__version__)'
# 只读枚举；没接硬件时提示未找到设备
.venv/bin/python 实际路径/enumerate_demo.py
# 真打开一次串口（置 DTR 后立即释放），验证权限确实生效；没接设备时提示未找到设备
.venv/bin/python 实际路径/open_demo.py
```

能打印版本号即安装到位；`enumerate()` 列出设备说明装包与 USB 识别正常，`open_demo` 打印 `[OK]` 才说明串口权限真正生效。

### 1.3 重装与换包

- **重装虚拟环境**：`import` 报错、装到一半中断这类说不清的问题，先 `rm -rf .venv` 后重做 §1.2 第 1–2 步。
- **换新 wheel**：新包放到 `<交付目录>`（原 wheel 所在目录），用新文件名重跑 §1.2 第 2 步。版本号变大时 `--upgrade` 直接替换；版本号没变（同版本重新打包）要加 `--force-reinstall`，否则 pip 会跳过。pip 认的是发行名 `exohand-sdk`，不是模块名 `exohand`。

---

## 2. 硬件连接

### 2.1 外骨骼（USB CDC）

![外骨骼 USB CDC 接线示意](images/exo-cdc-wiring.png)

| 项 | 说明 |
|---|---|
| 连接 | 一根 USB 线直插主机，设备侧是 USB CDC 虚拟串口，内核暴露为 `/dev/ttyACM*`，插拔后编号可能变 |
| 链路 | **独立于相机链路**：相机不取帧不影响 `state()`，串口断开也不影响相机 |
| 权限 | `/dev/ttyACM*` 默认只有 root 与 `dialout` 组成员能读写，普通用户打开会报 EACCES。装 §1.2 第 3 步的 udev 规则可免 sudo；或 `sudo usermod -aG dialout $USER` 后注销重登 |

接线后的逐级确认：

```bash
# 1) 本产品是否已枚举：VID 0483 + PID d301/d302
lsusb | grep -i '0483:d30[12]'
# 2) 权限列末尾的 + 表示设备带 ACL，即 uaccess 已生效
ls -l /dev/ttyACM*
# 3) 枚举（只读，不打开串口）
.venv/bin/python 实际路径/enumerate_demo.py
```

### 2.2 USB 相机

![USB 相机接线示意](images/exo-camera-wiring.png)

| 项 | 说明 |
|---|---|
| 连接 | 标准 UVC 相机，**USB 直插主机**，内核 `uvcvideo` 免驱；每个相机建一个 `/dev/videoN` 采集节点（还会多一个 metadata 节点，SDK 不列），各自一根 USB 线 |
| 枚举范围 | `enumerate()` 只列**本产品相机**（VID `1bcf` + 设备名 `SPCA2650` 前缀），PC 自带摄像头等其他 UVC 节点不列出；已知节点时 `open()` 不过滤，可直接打开 |
| 链路 | **独立于外骨骼串口**，不取帧不影响 `state()`，串口断开也不影响相机 |
| 权限 | 本机图形界面登录后免 sudo；SSH 远程使用需把用户加入 `video` 组，或由管理员单独放开节点权限 |
| 独占 | 一个相机节点（`/dev/videoN`）同一时刻只能被一个程序打开：已有一个程序在取流时，另一个再打开会失败（抛 `CameraException`，其 `code` 为 `CameraError.NOT_FOUND`）；两台相机是两个节点，可分别给不同程序 |

接线后的确认：

```bash
# 看相机节点在不在、属主与权限
ls -l /dev/video*
# 看每个节点驱动上报的设备名：本产品相机的设备名以 SPCA2650 开头
v4l2-ctl --list-devices
# 看节点被谁占着（没人占用时无输出；别的用户的进程可能要加 sudo 才显示）
fuser -v /dev/video0
# 只读枚举，取流前即关闭；只列本产品相机
.venv/bin/python 实际路径/camera_enumerate_demo.py
# 真打开一次相机并启动取流，打印信息后立即停流关闭，验证权限与 YUYV 协商
.venv/bin/python 实际路径/camera_open_demo.py /dev/video0
```

`v4l2-ctl` 不在时用 `lsusb | grep -i 1bcf` 确认模组已插上；枚举为空但 `ls /dev/video*` 有节点，说明设备名不匹配本产品，不是链路故障。像素格式、默认参数与取流细节见 A.2。

---

## 3. 示例与接口速查

### 3.1 样例

所有样例都支持 `-h`：只打印参数说明，不连设备，退出码 0。样例的设备节点、升级包与串口参数这样给：

- **设备节点（位置参数）** —— 连接类接口样例（`open_demo` / `device_demo` / `state_demo` 与除 enumerate 外的相机样例）把节点作为第一个位置参数（如 `/dev/ttyACM0` / `/dev/video0`）；不给时要求恰好枚举到一台设备，相机则取第一路。
- **升级包（位置参数）** —— `inspect_firmware_demo` / `upgrade_firmware_demo` 的第一个位置参数是升级包 `.fpk`；`exo_flash.py` 的包也是位置参数，串口改用 `--port`。
- **不接位置参数的样例** —— `camera_enumerate_demo` 列出全部本产品相机；`open_detected_demo` 用 `--side left` / `--side right` 限定侧别，省略时要求恰好枚举到一台；`exo_monitor.py` 串口用 `--port`，不给只列设备。

| 样例 | 对应接口 | 作用 |
|---|---|---|
| `exo_monitor.py` | `ExoHand.enumerate` / `open` / `state` | 不带 `--port` 只列设备；给了就连接并打印各关节角度。参数 `[--port /dev/ttyACM0] [--seconds 2] [--delta] [--no-dtr]` |
| `exo_flash.py` | `inspect_firmware_image` / `upgrade_firmware` | 固件升级（校验 → 确认 → 写入）。参数 `<升级包.fpk> [--port /dev/ttyACM0] [--inspect-only] [--yes] [--allow-downgrade] [--allow-mismatch] [--no-dtr]` |
| `exo_camera.py` | `Camera.enumerate` / `Camera.open` / `read_frame` | 枚举相机，取 30 帧统计帧率，可存 PGM。参数 `[设备节点] [帧数] [--save out.pgm]` |
| `exo_camera_snapshot.py` | `Camera.enumerate` / `Camera.open` / `read_frame` | 单帧转 RGB 存 PNG（仅标准库 zlib）。参数 `[设备节点] [--png out.png] [--warmup 3]` |
| `exo_camera_record.py` | `Camera.enumerate` / `Camera.open` / `read_frame` | 录像存 AVI（YUY2）。参数 `[设备节点] [--seconds 5] [--out out.avi]` |
| `enumerate_demo.py` | `ExoHand.enumerate` | 列出本产品设备（VID 0483 + PID D301/D302） |
| `open_demo.py` | `open` | 打开串口并置 DTR，确认链路可用 |
| `open_detected_demo.py` | `open_detected` | 按 USB PID 自动识别唯一一台并打开，`--side` 限定侧别 |
| `device_demo.py` | `device` | 设备标识与固件版本（首次调用查询一次，最长 1 s）；三个版本字段显示为可读文本 |
| `state_demo.py` | `state` | 轮询 5 次 × 100 ms，打印 7 路角度与故障位 |
| `inspect_firmware_demo.py` | `inspect_firmware_image` | 本地校验 `.fpk`，不连设备；需包路径 |
| `upgrade_firmware_demo.py` | `upgrade_firmware` | 不加 `--yes` 只做本地校验（不碰设备）；加 `--yes` 写入并核对版本，写更低版本还要加 `--allow-downgrade`。升级包须由固件侧提供（本包不含 `.fpk`），升级期间设备不响应查询、不能断电 |

**相机接口样例（不依赖外骨骼，可单独跑）**

| 样例 | 对应接口 | 作用 |
|---|---|---|
| `camera_enumerate_demo.py` | `Camera.enumerate` | 列出本产品相机（VID `1bcf` + 设备名 `SPCA2650`） |
| `camera_open_demo.py` | `Camera.open` | 打开并启动取流（协商 YUYV） |
| `camera_info_demo.py` | `info` | 节点名 / 设备名 / VID:PID |
| `camera_config_demo.py` | `config` | 请求参数与驱动实际生效参数的差异（`--width/--height/--fps/--buffers`） |
| `camera_read_frame_demo.py` | `read_frame` | 取一帧，打印元数据与 Y 分量统计（`--timeout`，默认 1000 ms） |

### 3.2 接口速查

**外骨骼 `exohand.ExoHand`（8 个接口）**

| 接口 | 作用 | 关键参数 | 返回 / 失败口径 |
|---|---|---|---|
| `enumerate` | 扫描本产品设备（VID 0483 + PID D301/D302） | 无 | `list[DeviceInfo]` |
| `open` | 建立 USB CDC 并置 DTR | 节点、`OpenOptions` | 对象；失败抛 `ExoException` |
| `open_detected` | 自动识别并打开唯一一台（可按侧别限定） | `Side`、`OpenOptions` | 对象；失败抛 `ExoException` |
| `device` | 标识与版本（首次调用查询一次版本，最长 1 s） | 无 | `DeviceInfo`（`version` 可能为 `None`） |
| `state` | 最近一帧编码器 | 无 | `EncoderState` / `None` |
| `inspect_firmware_image` | 本地校验 `.fpk` | 包字节 | `FirmwareImageInfo`；失败抛 `ExoException` |
| `upgrade_firmware` | 写固件并核对版本 | 包字节、`UpgradeOptions` | `UpgradeResult`（失败看 `status`，不抛；`close()` 后调用仍抛 `Closed`） |
| `format_version` | 版本号文本 `xx.xx.xx.xx`（`exohand.format_version(value)`，不在 `hand` 对象上） | 版本值 | `str`；任一字节越界返回空串，不抛异常 |

调用形态：静态方法（`enumerate` / `open` / `open_detected` / `inspect_firmware_image`）在 `exohand.ExoHand` 上调，其余在 `open()` 返回的 `hand` 上调，`format_version` 在 `exohand` 模块上。`close()` 不计入上表：用于断开连接，不调用也会在析构时断开，断开后对象不能再使用。

**外骨骼相机 `exohand.Camera`（5 个，独立链路）**

| 接口 | 作用 | 关键参数 | 返回 / 失败口径 |
|---|---|---|---|
| `enumerate` | 扫描本产品相机（VID `1bcf` + 设备名 `SPCA2650`） | 无 | `list[CameraInfo]` |
| `open` | 打开并启动取流（协商 YUYV） | 节点、`CameraConfig` | 相机对象；失败抛 `CameraException` |
| `info` | 节点名 / 设备名 / VID:PID | 无 | `CameraInfo` |
| `config` | 实际生效的宽高 / 缓冲数 | 无 | `CameraConfig` |
| `read_frame` | 取一帧原始 YUYV | 超时 ms | `Frame` / `None` |

---

## 附录 A 接口详解

### A.1 外骨骼 `exohand.ExoHand`（8 个接口）

#### A.1.1 `enumerate` —— 扫描设备

```
# 签名
enumerate()
```

**参数**：无。

**返回**：`list[DeviceInfo]`，按 `ttyACM` 序号升序；空列表 = 未发现本产品设备：

| 字段 | 类型 | 说明 |
|---|---|---|
| `tty_path` | `str` | `/dev/ttyACM*` 设备路径 |
| `side` | `Side` | 由 USB PID 判定：`0xD301` → `Left`，`0xD302` → `Right` |
| `usb_serial` | `str` | USB 序列号（转小写，可能为空） |
| `version` | `VersionInfo` / `None` | `VersionInfo` 含 `bootloader` / `firmware` / `hardware` 三个 `int`；枚举结果里恒为 `None`，建链后调 `device()` 才有值（取法见 A.1.4） |

`Side` 是 `IntEnum`，共三个值：

```
exohand.Side.Left      # 0
exohand.Side.Right     # 1
exohand.Side.Unknown   # 2，直接 open() 非本产品路径（如 pty）时才会出现
```

**要点**：

- 纯只读：只查 sysfs 属性，不打开串口，也不发帧。
- 过滤条件是 VID `0x0483` 且 PID 为 `0xD301` / `0xD302`；`0x5740`（标识电阻出错）等其他 PID 不会出现在结果里。
- 判定依据是 USB PID，与插在哪个口无关；拔插后 `ttyACM` 编号可能变化，每次启动都要重新枚举，不要写死路径。
- 枚举结果不告诉你设备是否正在上报角度（要看角度须 `open` 后读 `state()`）。
- `side` 只是设备上报的 PID，可能与实物外壳不符：多台设备同时接入时请结合 `usb_serial` 与实物动作确认。

**样例**：`实际路径/enumerate_demo.py`

#### A.1.2 `open` —— 建立 USB CDC 连接

```
# 签名
open(tty_path, options=None)
```

**参数**：

| 名称 | 类型 | 说明 |
|---|---|---|
| `tty_path` | `str` | 串口设备路径，一般取自 `enumerate()` |
| `options` | `OpenOptions` | 波特率与 DTR 时序；省略（`None`）即用默认构造的 `OpenOptions` |

`OpenOptions` 是无参构造的普通对象，字段直接赋值：

```
opts = exohand.OpenOptions()   # 无参构造，默认 4 Mbps / 置 DTR / 等 2000 ms

opts.baud         = 4000000      # 串口 line coding；实际带宽由 USB FS 决定，此项不改变带宽
opts.assert_dtr   = True         # 打开后置 DTR=1；协议要求 DTR=1 才能收发业务数据
opts.dtr_delay_ms = 2000         # 打开到置 DTR 之间的等待，避开 USB 枚举未完成

hand = exohand.ExoHand.open(tty_path, opts)
```

**返回**：`ExoHand`；返回时串口已打开、DTR 已置位、收帧线程已启动，但不校验对方是否本产品（pty 等非本产品路径也能打开，`device().side` 为 `Unknown`，见 A.1.1）。

**失败**：抛 `ExoException`，其 `code` 为 `Error.OpenFailed`（节点打不开 / 8N1 + 4 Mbps 设置失败 / DTR 置位失败）。

**要点**：

- `assert_dtr=true` 时顺序为 `open(8N1, baud)` → 等 `dtr_delay` → 置 DTR；提前置 DTR 会落在枚举未完成的窗口里。
- 读串口需要权限：装 udev 规则（§1.2 第 3 步，装完免 sudo）或把用户加入 `dialout` 组。
- 真实 USB CDC 设备必须保持默认 `assert_dtr=true`（协议要求 DTR=1）；只有 pty 这类不支持 DTR 的虚拟串口才需要 `assert_dtr=False`。
- 断开时不会向设备下发任何帧。
- 串口上跑的是 SDK 私有帧协议：不能用串口助手 / `cat` 直读，收发只能经本 SDK。

**样例**：`实际路径/open_demo.py`

#### A.1.3 `open_detected` —— 打开自动识别到的那一台

```
# 签名
open_detected(side=Side.Unknown, options=None)
```

**参数**：

| 名称 | 类型 | 说明 |
|---|---|---|
| `side` | `Side` | `Unknown`（默认）要求恰好枚举到一台；`Left` / `Right` 时只在枚举结果里挑该侧 |
| `options` | `OpenOptions` | 波特率与 DTR 时序（同 A.1.2） |

**返回**：`ExoHand`（建链后的状态同 A.1.2）：先按 `side` 从 `enumerate()` 结果里挑出一台再 `open()`；打开后的侧别用 `device().side` 读（见 A.1.4）。

**失败**：抛 `ExoException`，其 `code` 为 `Error.OpenFailed`（一台都没枚举到 / 指定侧别不存在 / 节点打不开 / DTR 置位失败）或 `Error.InvalidArgument`（多台接入且无法判定，含两台同侧）。

**要点**：

- 不额外下发任何帧：「识别到的」就是 `enumerate()` 认出的设备（VID 0483 + PID D301/D302），`side` 只做筛选，不改变侧别判定。
- 侧别取自 USB PID，可能与外壳标注不符；两台同侧时本接口分不出来，改用 `open(tty_path)` 显式给串口。
- 报 `InvalidArgument` 时消息里按行列出候选端口、侧别与序列号，从中挑一项用 `open()` 即可。
- pty 这类虚拟串口不在 sysfs 枚举结果里，本接口对它不可用（`open()` 可以）。
- 拔插后 `ttyACM` 编号可能变，控制程序优先调本接口，不要写死路径。

**样例**：`实际路径/open_detected_demo.py`

#### A.1.4 `device` —— 设备标识与版本

```
# 签名
device()
```

**参数**：无。

**返回**：`DeviceInfo`（字段同 A.1.1），其中 `version`（`VersionInfo`）在首次调用时向设备查询后填入：

```
info = hand.device()      # DeviceInfo，字段只读

info.version.bootloader   # int，引导版本
info.version.firmware     # int，固件版本
info.version.hardware     # int，硬件版本
```

**失败**：只在对象已 `close()` 后调用时抛 `ExoException`，其 `code` 为 `Error.Closed`；版本查询失败不抛（见上）。

**要点**：

- **首次调用会发一次版本查询，最长等 1 s**，结果缓存在对象里；建议建链后先调一次，避免在控制循环里首次取样被阻塞。
- 查询失败（超时 / 应答异常 / 链路断开）**不抛异常、不重试**（码表见 A.3），只记一条 stderr 告警：`version` 为 `None`，`tty_path` / `side` / `usb_serial` 不受影响，取数照常。
- 要重新查版本只能重开连接；升级成功后版本缓存会作废，下次调用重新查询。
- 三个版本号原样返回，未做语义拆分；可读文本用 `exohand.format_version`（见 A.1.8）。

**样例**：`实际路径/device_demo.py`

#### A.1.5 `state` —— 最近一帧编码器

```
# 签名
state()
```

**参数**：无。

**返回**：最近一帧编码器的副本；建链后还没收到过编码器帧时返回 `None`。

| 字段 / 方法 | 说明 |
|---|---|
| `fault_bits` | `int` 位图：第 i 位为 1 表示 Ji 编码器异常（第 0 位对应 J0，最高用到第 6 位）；平时直接用 `has_fault(i)`，不必自己拆位 |
| `joint_deg` | 7 关节角度，单位**度**（设备上报 0.01°，SDK 已换算） |
| `received_at_us` | 主机侧到达时刻 µs，只能相对比较；用 `time.monotonic()` 求帧龄 |
| `has_fault(joint)` | 该路是否异常；关节号越界返回 `False` |

关节编号（7 路，另 2 个联动关节无独立编码器）：

| 通道 | 物理关节 | 通道 | 物理关节 |
|---|---|---|---|
| J0 | 拇指侧摆 | J4 | 食根屈 |
| J1 | 拇根屈 | J5 | 食中屈 |
| J2 | 拇中屈（顶节联动） | J6 | 中根屈（中节联动） |
| J3 | 食指侧摆 | — | — |

**失败**：还没收到过帧、且链路已出错（如建链后立刻拔线）时抛 `ExoException`（其 `code` 为对应 `Error` 成员）；收到过帧后读到的始终是最近一帧缓存。

**要点**：

- 纯读缓存：不发起通信、不等待新帧，可在任意线程调用，适合控制循环取样。
- 只保留最新一帧、不排队：设备约 500 Hz 上报，轮询周期大于 2 ms 就会漏掉中间帧。
- 某路编码器异常时设备仍带缓存角度上报，`has_fault(i)` 为真即该路角度不可信。
- `received_at_us` 是主机收到该帧的时刻，不是设备采样时刻；掉流后读到的仍是旧帧，要用帧龄才能发现。
- 只含编码器数据，没有温度 / 电流 / 控制模式。
- 各路零点是设备自身电气零点，轴与轴之间没有统一基准，不要拿 `joint_deg` 的绝对值跨轴比较。

**样例**：`实际路径/state_demo.py`

#### A.1.6 `inspect_firmware_image` —— 校验升级包

```
# 签名
inspect_firmware_image(image)      # image: bytes
```

**参数**：

| 名称 | 类型 | 说明 |
|---|---|---|
| `image` | `bytes` | 整个 FPK 升级包文件内容 |

**返回**：`FirmwareImageInfo`：

| 字段 | 类型 | 说明 |
|---|---|---|
| `firmware_version` / `hardware_version` / `bootloader_version` | `int` | 包头声明的三个版本号 |
| `vid` / `pid` / `bid` | `int` | 包的目标型号（`vid` 是包内厂商号 `0x5852`，不是 USB VID） |
| `payload_size` | `int` | 实际下发字节数，与进度的 `bytes_total` 相同 |
| `project` | `str` | 工程标识，可能为空 |

**失败**：抛 `ExoException`，其 `code` 为 `Error.InvalidArgument`，消息点名是哪一项没过。

**要点**：

- 纯本地：不打开串口、不碰设备，可在没接硬件的机器上预检。
- 校验覆盖包头结构与 CRC、总长、包体 MD5、包内厂商号与加载/入口地址，任一项不符即拒绝。
- 只保证包结构完整，**不判断与当前设备是否匹配**（型号 / 版本比对在 `upgrade_firmware` 里做）。
- 与 `upgrade_firmware` 共用同一套校验：本接口通过，升级仍可能失败；本接口不通过，升级一定不会开始。

**样例**：`实际路径/inspect_firmware_demo.py`

#### A.1.7 `upgrade_firmware` —— 升级固件

```
# 签名
upgrade_firmware(image, options=None)
```

**参数**：

| 名称 | 类型 | 说明 |
|---|---|---|
| `image` | `bytes` | 整个 FPK 升级包文件内容 |
| `options` | `UpgradeOptions` | 超时、回调与放行开关，通常用默认 |

`UpgradeOptions` 是无参构造的普通对象，字段直接赋值：

```
opts = exohand.UpgradeOptions()          # 无参构造，默认值来自 C++ 默认配置

opts.on_progress             = None        # 进度回调 fn(progress)，入参含 stage / bytes_done / bytes_total
opts.erase_timeout_ms        = 12000       # 送包头触发擦除后的等待上限
opts.chunk_timeout_ms        = 3000        # 单条包体分片的应答等待上限
opts.reboot_timeout_ms       = 90000       # 结束校验后等重启并读回版本的窗口
opts.verify_after_reboot     = True        # 关掉则结束应答到达即返回，失败结论退化为 UNVERIFIED
opts.allow_hardware_mismatch = False       # 包内型号 / 硬件 / 引导版本与设备不符时是否照写
opts.allow_downgrade         = False       # 包内版本低于设备当前版本时是否照写

result = hand.upgrade_firmware(image, opts)
```

**返回**：`UpgradeResult`：`status`（下表）、`device_status_code`（仅 `REJECTED` 时有诊断意义）、`message`（可直接打印的一句话，含升级前后版本或未通过项）。

| `status` | 含义 | 建议动作 |
|---|---|---|
| `OK` | 重启后版本与包头一致 | 正常结束；通常已自动重连 |
| `INVALID_IMAGE` | 本地校验失败，未发任何帧 | 按 `message` 修包；设备未受影响 |
| `HARDWARE_MISMATCH` | 包与设备型号 / 版本不符，或未经允许的降级；未开始写 | 换包或显式放开 `allow_*` |
| `NOT_SUPPORTED` | 侧别未知时左右两个主机号都无应答，定不出侧别 | 查端口与供电后重试 |
| `BUSY` | 同一对象已有一次升级在进行 | 等前一次结束 |
| `REJECTED` | 设备返回非 0 状态码 | 结合 `device_status_code` 与 `message` 判断，可重来 |
| `TRANSFER_FAILED` | 超时 / 应答不符 / 重试耗尽，或重启后仍是旧版本 | 可重来（先重连确认当前版本） |
| `UNVERIFIED` | 结束未确认，或重启后未能在窗口内读回 / 核对版本 | **先重连读版本** |

进度阶段：`VALIDATING` → `ERASING` → `WRITING`（每片一次）→ `VERIFYING` → `WAITING_REBOOT`。

**失败**：只在对象已 `close()` 后调用时抛 `ExoException`，其 `code` 为 `Error.Closed`；升级本身的失败都在返回的 `status` 里。

**要点**：

- **阻塞且独占端口**：本 SDK 唯一写设备的操作，调用期间 `state()` 停在最后一帧、`device()` 只返回缓存值（此前没查过版本时 `version` 为 `None`），设备也不再上报编码器帧；不要在别的线程同时操作同一对象。
- 结束后**自动重连**：先试原 `tty_path`，失败则按 USB 序列号 / 侧别重新枚举（重启后编号可能变），最多约 5 s；成功后读取线程自动恢复。
- **`UNVERIFIED` 不能自动重试**：设备可能已在新固件上运行，正确做法是先重连读 `device().version`，与 `inspect_firmware_image` 的版本比对后再决定。
- 分片大小由 SDK 按升级前固件版本自动在 1024 / 480 字节之间切换，调用方不用关心。
- 进度回调在调用方线程同步触发：回调内只做记录或刷新界面，不要调用本 SDK、不要长时间阻塞。
- 超时只是主机的等待上限，不代表设备没执行；`TRANSFER_FAILED` 后设备可能停在下载态，重新升级即可覆盖。

**样例**：`实际路径/upgrade_firmware_demo.py`

#### A.1.8 `format_version` —— 版本号文本

```
# 签名
format_version(value)
```

**参数**：

| 名称 | 类型 | 说明 |
|---|---|---|
| `value` | `int` | 设备原始版本号，如 `hand.device().version.firmware` |

**返回**：`str`：`xx.xx.xx.xx`，每段两位十进制、不带前缀，如 `0x1A0B0500` → `'26.11.05.00'`。

**失败**：越界不抛异常（返回空串）；参数类型不对时由绑定层报 `TypeError`。

**要点**：

- 本 SDK 只有 USB CDC 一条链路，版本号一律按十进制字节解释，没有其他编码方式。
- 只做显示格式化：不发帧、不改缓存，`device()` 返回的原始数值不变。
- 任一字节 > 99 时返回空串，不抛异常；`device_demo.py` 遇到空串退回十六进制显示。

**样例**：`实际路径/device_demo.py`

### A.2 外骨骼相机 `exohand.Camera`（5 个接口）

相机与外骨骼串口**完全独立**：两者不共享生命周期，也不需要先连外骨骼。相机是标准 UVC 设备，各自一根 USB 线接入主机，免驱，由内核暴露成 `/dev/videoN` 采集节点；此外还会生成一个 metadata 节点，`enumerate()` 不列出。`enumerate()` 只列本产品相机（VID `1bcf` + 设备名 `SPCA2650`），PC 自带摄像头等其他 UVC 节点不列出；`open()` 不做这层过滤，已知节点时可直接打开。SDK 只交**原始 YUYV 像素**，不解码、不转 RGB，转换与编码由上层完成。

#### A.2.1 `enumerate` —— 扫描本产品相机

```
# 签名
enumerate()
```

**参数**：无。

**返回**：`list[CameraInfo]`，按设备节点号升序；空列表 = 没有本产品相机（没插，或插了但节点不匹配本产品判据）：

| 字段 | 类型 | 说明 |
|---|---|---|
| `device` | `str` | 设备节点，如 `/dev/video0` |
| `name` | `str` | 驱动上报的设备名（V4L2 `card`），本产品为 `SPCA2650 …` |
| `vid` | `int` | USB Vendor ID，本产品为 `0x1bcf` |
| `pid` | `int` | USB Product ID；随模组 SKU / 批次变，只作展示 |

**要点**：

- 扫描 `/dev/video0..63`，按 VID + 设备名只返回**本产品相机**；PC 自带摄像头等其他 UVC 节点、metadata 节点都不列出。
- 判据是 `vid == 0x1bcf` 且设备名以 `SPCA2650` 开头：设备名由模组固件给出、同型号一致，模组换 SKU（`pid` 变了）也照样认得。
- 没插相机返回空列表、**不抛异常**；节点被其他进程独占时同样跳过。排查时先用 `ls /dev/video*` / `v4l2-ctl --list-devices` 确认节点与设备名。
- `pid` 只用于展示，不要拿它判断型号。UVC 序列号不唯一（同型号常见 `01.00.00`），多路相机的归属按设备节点 / USB 端口路径判断，不要用序列号。
- 枚举对每个候选节点短暂打开、读取能力信息后立即关闭，不启动取流、不长期占用节点。

**样例**：`实际路径/camera_enumerate_demo.py`

#### A.2.2 `open` —— 打开并启动取流

```
# 签名
open(device, config=None)
```

**参数**：

| 名称 | 类型 | 说明 |
|---|---|---|
| `device` | `str` | 设备节点，取自 `enumerate()` |
| `config` | `CameraConfig` | 采集参数；省略（`None`）即用默认构造的 `CameraConfig` |

`CameraConfig` 是无参构造的普通对象，字段直接赋值：

```
cfg = exohand.CameraConfig()   # 无参构造，默认 640×480 / 30 fps / 4 个缓冲

cfg.width        = 640           # 请求宽度（像素），须为正且 ≤ 8192
cfg.height       = 480           # 请求高度（像素），同上
cfg.fps          = 30            # 请求帧率，1..240；只透传，实际帧率由设备档位决定
cfg.buffer_count = 4             # mmap 缓冲数，2..8

camera = exohand.Camera.open("/dev/video0", cfg)
```

**返回**：`Camera`；打开即完成协商并启动取流。

**失败**：抛 `CameraException`。

| 错误码 | 触发条件 |
|---|---|
| `NOT_FOUND` | 节点不存在 / 被独占 / 无权限 |
| `UNSUPPORTED` | 不是采集节点，或不支持 YUYV / 流式采集；消息里带驱动实际支持的格式，常见是只有 MJPG |
| `INVALID_ARGUMENT` | 宽高、帧率、缓冲数越界 |
| `IO` | 申请缓冲 / mmap / 启动取流失败 |

**要点**：

- 固定协商 **YUYV**：宽高不支持时就近取整，实际值可能和请求不同，但不报错。
- `fps` 只透传请求值，驱动可能忽略或调整，不保证也不构成上限；`config()` 回显的 `fps` 同样是请求值，`width` / `height` / `buffer_count` 才是协商后的真值。外骨骼侧实测 640×480 YUYV 约 20 fps（请求 30 也只给 20）。
- 一个设备节点只能被一个进程独占；`close()` 主动停流、解映射并关闭，不调用也会在析构时执行。

**样例**：`实际路径/camera_open_demo.py`

#### A.2.3 `info` —— 设备标识

```
# 签名
info()
```

**参数**：无。

**返回**：`CameraInfo`（字段同 A.2.1；打开时读取并缓存，无 USB 开销，每次调用返回副本）。

**失败**：只在相机已 `close()` 后调用时抛 `CameraException`；缓存读取不访问设备。

**要点**：

- 要知道机器上插了哪几路本产品相机，用 `enumerate()`，不要靠 `info()`。

**样例**：`实际路径/camera_info_demo.py`

#### A.2.4 `config` —— 采集参数读回

```
# 签名
config()
```

**参数**：无。

**返回**：`CameraConfig`（字段同 A.2.2）：`width` / `height` / `buffer_count` 是协商后的真值，`fps` 仅回显请求值。

**失败**：同 A.2.3（只在相机已 `close()` 后调用时抛 `CameraException`）。

**要点**：

- 一次 `open` 期间参数不变；换档位只能重新 `open`。

**样例**：`实际路径/camera_config_demo.py`

#### A.2.5 `read_frame` —— 取一帧

```
# 签名
read_frame(timeout_ms=1000)
```

**参数**：

| 名称 | 类型 | 说明 |
|---|---|---|
| `timeout_ms` | `int` | 最长阻塞时间，默认 1000 |

**返回**：`Frame` / `None`，取到帧时为 `Frame`，这段时间没有可用帧时为 `None`。

**失败**：抛 `CameraException`，`code` 为 `IO`（取流失败：中途拔出、断电、流中断、异常缓冲）。`timeout_ms` 为负按 0 处理（立即返回 `None`）。

`Frame` 字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `data` | `bytes` | 原始像素，**未解码** |
| `size` | `int` | 有效字节数，通常 = `stride * height` |
| `width` / `height` | `int` | 帧尺寸，等于 `config()` 的值 |
| `stride` | `int` | 每行字节数，固定 = `width * 2`，无行尾 padding |
| `timestamp_us` | `int` | 设备时间戳 µs；0 = 设备未提供；与编码器帧不同源 |

格式固定为 **YUYV**（YUV 4:2:2 打包，每像素 2 字节）：每 4 字节 = `Y0 U Y1 V`，两个像素共用一组 `U` / `V`。

**要点**：

- 解析像素时按 `Frame.stride` 跳行、按 `Frame.size` 取有效字节（`size` 取驱动上报的 `bytesused`）。
- `data` 是副本，可长期持有（640×480 每帧约 600 KB）。
- 返回「无帧」只表示这段时间没有可用帧（超时，或该帧被驱动标记损坏并丢弃），不区分原因，可直接再调。
- 阻塞至多 `timeout_ms`，内部无线程、无回调；等待期间释放 GIL。
- 相机掉线不体现在帧内容里，靠下一次调用抛 `IO` 发现，之后需重新 `open`。

**样例**：`实际路径/camera_read_frame_demo.py`（单帧元数据）、`实际路径/exo_camera.py`（连续 30 帧统计帧率）、`实际路径/exo_camera_snapshot.py`（存 PNG）、`实际路径/exo_camera_record.py`（录像）

### A.3 错误码

`ExoException.code` 取值（CamelCase）：

| 错误码 | 含义 | 出现位置 |
|---|---|---|
| `Ok` | 成功语义，不会出现在异常里 | — |
| `OpenFailed` | 串口打不开 / termios 设置失败 / DTR 置位失败；自动识别时一台都没枚举到或指定侧别不存在 | 由 `open` / `open_detected` 抛出 |
| `IoError` | 读写出错、链路断开（USB 拔出） | 内部收发路径 |
| `Timeout` | 查询在超时内无应答 | 内部收发路径 |
| `Protocol` | 应答长度或内容不符合协议 | 内部收发路径 |
| `Closed` | 端口已关闭后仍尝试收发 | 由 `device` / `upgrade_firmware` 在 `close()` 后调用时抛出，其余在内部收发路径 |
| `InvalidState` | 已有一条查询未完成，不能并发查询 | 内部收发路径 |
| `InvalidArgument` | 升级包不合法；自动识别时多台接入且无法判定 | 由 `inspect_firmware_image` / `open_detected` 抛出 |
