# -*- coding: utf-8 -*-
"""
RTT 后端：拉起 OpenOCD、动态生成 cfg、等端口就绪、读 RTT 数据。

对外只暴露 RttSession，回调式，不依赖 Qt。

三极客智嵌社 TriGeek · brilliant
基于 OpenOCD 适配，非原创开发
"""

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time

CREATE_NO_WINDOW = 0x08000000

# 生成到临时目录，出问题可以直接打开看
CFG_PATH = os.path.join(tempfile.gettempdir(), "stlink_rtt_last.cfg")
# 记住每个芯片上次命中的区域，下次优先扫，省几秒
MEM_PATH = os.path.join(tempfile.gettempdir(), "stlink_rtt_region.json")


# --------------------------------------------------------------------------
# 路径
# --------------------------------------------------------------------------
def res_root():
    """打包后取解压目录，源码运行取本文件目录。"""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def find_openocd():
    """返回 openocd 根目录（里面有 bin/ 和 scripts/），找不到返回 None。"""
    root = res_root()
    cands = [
        os.path.join(root, "openocd"),                    # 打包后 _MEIPASS/openocd
        os.path.join(root, "..", "openocd"),              # 与 STLink-RTT 并列
        os.path.join(root, "..", "..", "openocd"),        # 上一级目录
    ]
    for c in cands:
        c = os.path.abspath(c)
        if os.path.isfile(os.path.join(c, "bin", "openocd.exe")):
            return c
    return None


def free_port():
    """让系统分配一个空闲端口，避免 9090 被占。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]
    finally:
        s.close()


# --------------------------------------------------------------------------
# 上次命中的区域
# --------------------------------------------------------------------------
def load_region(chip_name):
    try:
        with open(MEM_PATH, "r", encoding="utf-8") as f:
            return json.load(f).get(chip_name)
    except (OSError, ValueError):
        return None


def save_region(chip_name, region):
    try:
        data = {}
        if os.path.isfile(MEM_PATH):
            try:
                with open(MEM_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, ValueError):
                data = {}
        data[chip_name] = region
        with open(MEM_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except OSError:
        pass


# --------------------------------------------------------------------------
# cfg 生成
# --------------------------------------------------------------------------
CFG_TMPL = """# 由 ST-Link RTT 打印助手自动生成，可删除
# 芯片: {chip}   速度: {speed} kHz   端口: {port}

init
reset run
sleep 800

set regions {{
{regions}
}}

set ok 0
set first 1
foreach r $regions {{
    lassign $r addr size name
    if {{!$first}} {{ catch {{rtt stop}} }}
    set first 0
    if {{[catch {{rtt setup $addr $size "SEGGER RTT"}} e1]}} {{
        echo "RTT: setup failed on $name"
        continue
    }}
    if {{[catch {{rtt start}} e2]}} {{
        echo "RTT: not in $name"
    }} else {{
        echo "RTT: FOUND in $name  ($addr + $size)"
        set ok 1
        break
    }}
}}

if {{$ok}} {{
    rtt server start {port} 0
    echo "RTT: ready on 127.0.0.1:{port}"
}} else {{
    echo "RTT: NOT FOUND in any region"
    shutdown
}}
"""


def write_cfg(chip, speed, port, regions):
    lines = []
    for addr, size, name in regions:
        lines.append('    {0x%08X 0x%08X "%s"}' % (addr, size, name))
    text = CFG_TMPL.format(
        chip=chip["name"], speed=speed, port=port, regions="\n".join(lines)
    )
    with open(CFG_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return CFG_PATH


# --------------------------------------------------------------------------
# 会话
# --------------------------------------------------------------------------
class RttSession:
    """
    一次连接的生命周期。

    log_cb(str)           OpenOCD 输出的一行
    data_cb(bytes)        RTT 原始数据块
    state_cb(str, str)    searching / connected / reconnecting / failed / closed
    """

    def __init__(self, chip, speed, log_cb=None, data_cb=None, state_cb=None):
        self.chip = chip
        self.speed = str(speed)
        self.log_cb = log_cb or (lambda s: None)
        self.data_cb = data_cb or (lambda b: None)
        self.state_cb = state_cb or (lambda s, m: None)

        self.port = 0
        self.proc = None
        self.sock = None
        self._stop = threading.Event()
        self._threads = []

    # ---------------------------------------------------------------- start
    def start(self):
        ocd = find_openocd()
        if not ocd:
            self.state_cb("failed", "找不到 openocd 目录，请确认它和本程序在一起")
            return False

        self.port = free_port()

        # 上次命中的区域排到最前，避免每次从头扫
        regions = list(self.chip["ram"])
        last = load_region(self.chip["name"])
        if last:
            regions.sort(key=lambda r: 0 if r[2] == last else 1)
            self.log_cb("[提示] 上次在 %s 命中，优先扫描" % last)

        cfg = write_cfg(self.chip, self.speed, self.port, regions)

        cmd = [
            os.path.join(ocd, "bin", "openocd.exe"),
            "-s", os.path.join(ocd, "scripts"),
            "-f", "interface/stlink.cfg",
            "-c", "transport select swd",
            "-c", "gdb port disabled",
            "-c", "telnet port disabled",
            "-c", "tcl port disabled",
            "-f", "target/" + self.chip["target"],
            "-c", "adapter speed %s" % self.speed,
            "-f", cfg,
        ]
        self.log_cb(" ".join(cmd))
        self.state_cb("searching", None)

        try:
            self.proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=CREATE_NO_WINDOW,
            )
        except OSError as e:
            self.state_cb("failed", "启动 openocd 失败：%s" % e)
            return False

        t = threading.Thread(target=self._read_log, daemon=True)
        t.start()
        self._threads.append(t)

        t = threading.Thread(target=self._wait_ready, daemon=True)
        t.start()
        self._threads.append(t)
        return True

    # ----------------------------------------------------------------- stop
    def stop(self):
        self._stop.set()
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=2)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    self.proc.kill()
                except OSError:
                    pass
        self.state_cb("closed", None)

    def is_running(self):
        return self.proc is not None and self.proc.poll() is None

    # ------------------------------------------------------------ internals
    def _read_log(self):
        proc = self.proc
        if not proc or not proc.stdout:
            return
        try:
            for raw in iter(proc.stdout.readline, b""):
                if self._stop.is_set():
                    break
                line = raw.decode("utf-8", "replace").rstrip("\r\n")
                if not line:
                    continue
                self.log_cb(line)
                if line.startswith("RTT: FOUND in "):
                    name = line[len("RTT: FOUND in "):].split("  (")[0].strip()
                    save_region(self.chip["name"], name)
        except (OSError, ValueError):
            pass

    def _try_connect(self, timeout_s):
        """端口能连上 = RTT 服务已就绪，这是唯一判据。"""
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            if self._stop.is_set():
                return None
            if self.proc is None or self.proc.poll() is not None:
                return None
            try:
                s = socket.create_connection(("127.0.0.1", self.port), timeout=1.0)
                s.settimeout(0.5)
                return s
            except OSError:
                time.sleep(0.2)
        return None

    def _wait_ready(self):
        s = self._try_connect(25)
        if s is None:
            if self._stop.is_set():
                return
            if self.proc is not None and self.proc.poll() is not None:
                self.state_cb(
                    "failed",
                    "OpenOCD 已退出，未建立 RTT 通道（看下方日志：多半是没找到控制块，"
                    "或 ST-Link 被 Keil 占用）",
                )
            else:
                self.state_cb("failed", "等待 RTT 通道超时（25 秒）")
            return

        self.sock = s
        self.state_cb("connected", None)

        # 长连接：OpenOCD 偶尔会主动断开，自动接回来
        while not self._stop.is_set():
            self._read_data()
            if self._stop.is_set():
                return
            self.state_cb("reconnecting", None)
            s = self._try_connect(8)
            if s is None:
                if not self._stop.is_set():
                    self.state_cb("closed", "RTT 通道断开，重连失败")
                return
            self.sock = s
            self.state_cb("connected", None)

    def _read_data(self):
        while not self._stop.is_set():
            try:
                chunk = self.sock.recv(8192)
            except socket.timeout:
                continue
            except OSError:
                break
            if not chunk:
                break
            self.data_cb(chunk)
        try:
            if self.sock:
                self.sock.close()
        except OSError:
            pass
        self.sock = None
