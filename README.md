# ST-Link RTT 打印助手

> 没有 J-Link，也能用 RTT。选芯片 → 点连接 → 直接看打印。

一个把 OpenOCD 和 RTT 封装起来的 Windows 小工具。不用 bat，不用 PuTTY，不用记端口，双击就能用。

![界面截图](docs/screenshot.png)

## 为什么需要它

SEGGER RTT 的本质，是固件在 RAM 里放一个控制块，调试器直接读这块内存拿打印。**它和调试器品牌无关** —— 只要能读目标 RAM，ST-Link 一样能用，只是官方只给了 J-Link 的客户端。

用 OpenOCD 可以在命令行实现这件事，但流程是：开一个窗口跑 OpenOCD、开另一个窗口连 9090 端口、还要记住芯片型号和 RAM 地址。切来切去很烦，换个工程还得改地址。

这个工具把这一串包成了一个界面。

## 特性

- **选芯片即用**：内置 18 个 STM32 系列，自动匹配 OpenOCD target 脚本和 RAM 扫描区域
- **单文件**：40 MB 的 exe，OpenOCD 已打包在内，目标机器不需要装 Python
- **HEX 模式**：按十六进制看原始字节，抓二进制协议（雷达包、自定义帧）必备
- **自动记忆**：记住上次命中的 RAM 区域，第二次连接快数倍
- **断线重连**：OpenOCD 偶尔主动断开，程序自己接回来
- **端口不冲突**：每次让系统分配空闲端口，不用再和 9090 抢
- **时间戳**：每行可加 `[时:分:秒]`，看时序用

## 快速开始

### 直接用

1. 把仓库拉下来，`dist/STLinkRTT-v1.0.0.exe` 就在里面，不需要编译、不需要装 Python
2. 双击运行（首次启动要解压，等 3~5 秒）
3. 芯片选你的型号，SWD 速度一般不用改
4. 点「连接」，状态栏会显示正在扫哪个 RAM 区域
5. 连上后**复位一下板子**，打印就出来了

目标机器需要装过 ST-Link 驱动（装 Keil MDK 或 STM32CubeProgrammer 时会带上）。

### 从源码运行

```bash
pip install -r requirements.txt
python src/rtt_gui.py
```

源码运行需要 OpenOCD，放在与 `STLink-RTT` 并列的 `openocd/` 目录下，详见[构建](#构建)。

## 芯片支持

| 系列 | 系列 | 系列 |
|---|---|---|
| STM32C0 | STM32G0 | STM32L5 |
| STM32F0 | STM32G4 | STM32U0 |
| STM32F1 | STM32H7 | STM32U5 |
| STM32F2 | STM32L0 | STM32WB |
| STM32F3 | STM32L1 | STM32WL |
| STM32F4 | STM32L4 | STM32F7 |

加新芯片改 `src/chips.py` 一行的事：填 OpenOCD 的 target 脚本名，和这块芯片的 RAM 区域列表。

```python
dict(name="STM32H7", target="stm32h7x.cfg", ram=[
    (0x24000000, 0x00080000, "AXI SRAM"),
    (0x20000000, 0x00020000, "DTCM"),
    (0xD0800000, 0x00200000, "SDRAM Bank2"),
]),
```

## 工作原理

```
┌──────────────┐   SWD    ┌──────────┐   TCP    ┌──────────────┐
│  STM32 目标  │ ◄──────► │ OpenOCD  │ ◄──────► │  本工具界面  │
│  RAM 里的    │          │ (子进程) │  随机端口 │  PySide6     │
│  RTT 控制块  │          │          │          │              │
└──────────────┘          └──────────┘          └──────────────┘
```

界面启动 OpenOCD 子进程，用一份动态生成的 cfg 让它扫描 RTT 控制块，找到后开一个 TCP 端口转发通道 0 的数据。界面连上这个端口，把字节流解码显示。

几个实现上的选择：

- **端口能连上 = 就绪**。不解析 OpenOCD 的 stdout 来判断状态，因为用管道接管后 C 层会全缓冲，输出时机不可靠；轮询 connect 成功才是唯一可信的判据。
- **RAM 区域按芯片列表扫**。控制块是普通全局变量，链接脚本决定它落在哪，编译期才知道地址。所以只能按区域找，命中即停。
- **记住上次命中的区域**。H7 的 SDRAM 有 2 MB，扫一遍要好几秒；记下来下次直接扫那里。

## 常见问题

**连不上，日志显示 `Error: open failed`**

ST-Link 被别的程序占用了。Keil 进入调试状态会独占调试器，先退出调试。也可能是驱动没装。

**连不上，日志显示 `rtt: No control block found`**

扫描区域不对，或者固件里没编进 RTT。先确认 `SEGGER_RTT.c` 在工程里、`SEGGER_RTT_printf` 真的被调用到。如果固件没问题，多半是这块芯片的 RAM 布局和表里写的不一致 —— 生成的 cfg 在 `%TEMP%\stlink_rtt_last.cfg`，可以看到实际扫了哪些地址。

**连上了，但一个字都不打印**

固件没在打。RTT 控制块存在不代表有数据，检查打印语句是否执行到。注意 RTT 缓冲区满了以后，非阻塞模式会丢数据。

**日志显示 `init mode failed (unable to connect to the target)`**

这是调试器和目标芯片之间的事，不是本工具的问题。检查板子供电、SWD 接线、复位引脚，以及目标是不是进了低功耗模式。

**第一次连接要等好几秒**

正常。控制块地址每个工程都不一样，只能扫。片内 RAM 一般 1~2 秒，H7 的 SDRAM 要 5 秒以上。连过一次就快了。

**Keil 和这个工具能同时用吗**

不能。同一时间只能有一个程序占用 ST-Link。

## 构建

需要 Python 3.10+、PySide6、PyInstaller，以及一份 xPack OpenOCD。

```bash
# 1. 准备虚拟环境
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# 2. 准备 OpenOCD（约 9 MB，解压版）
#    下载：https://github.com/xpack-dev-tools/openocd-xpack/releases
#    解压到与 STLink-RTT 并列的 openocd/，确保存在 bin/openocd.exe

# 3. 打包
build.bat
```

产物在 `dist/STLinkRTT-v1.0.0.exe`。

目录结构：

```
STLink-RTT/
├── src/
│   ├── rtt_gui.py      界面（PySide6）
│   ├── rtt_core.py     OpenOCD 进程管理、cfg 生成、RTT 读取
│   └── chips.py        芯片与 RAM 区域表
├── dist/               打包产物，随仓库提供，clone 后可直接运行
│   └── STLinkRTT-v1.0.0.exe
├── docs/
│   └── screenshot.png
├── build.bat
└── requirements.txt
```

## 致谢与许可

本工具的 RTT 能力来自 [OpenOCD](https://openocd.org/) 的 `rtt` 命令族，本项目只是在它外面套了一层界面。

- 本项目源码：MIT License，见 [LICENSE](LICENSE)
- OpenOCD：GPL-2.0。`dist/STLinkRTT-v1.0.0.exe` 内含 OpenOCD 二进制（xPack 构建），因此**该二进制分发包整体按 GPL-2.0 分发**。OpenOCD 源码可从 [xpack-dev-tools/openocd-xpack](https://github.com/xpack-dev-tools/openocd-xpack) 获取。
- 如果你要二次分发这个 exe，请一并遵守 GPL-2.0 的要求。

---

三极客智嵌社 TriGeek · brilliant
