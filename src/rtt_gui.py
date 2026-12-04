# -*- coding: utf-8 -*-
"""
ST-Link RTT 打印助手 —— 图形界面

选芯片 -> 连接 -> 直接看打印，不用 bat、不用 PuTTY。

三极客智嵌社 TriGeek · brilliant
基于 OpenOCD 适配，非原创开发
"""

import json
import os
import sys
import tempfile
import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from chips import CHIPS, DEFAULT_CHIP, SPEEDS, get_chip
from rtt_core import CFG_PATH, RttSession, find_openocd

APP_TITLE = "ST-Link RTT 打印助手"
APP_VER = "v1.0.0"
TEAM = "三极客智嵌社 TriGeek · brilliant"

UI_PATH = os.path.join(tempfile.gettempdir(), "stlink_rtt_ui.json")


def load_ui():
    try:
        with open(UI_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_ui(data):
    try:
        with open(UI_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except OSError:
        pass


def make_assets():
    """
    生成下拉箭头和对勾图标，QSS 直接引用。
    这样不用往仓库里塞图片，也不受工作目录影响。
    """
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QPolygonF

    d = os.path.join(tempfile.gettempdir(), "stlink_rtt_assets")
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        return "", ""

    arrow = os.path.join(d, "arrow.png")
    check = os.path.join(d, "check.png")

    try:
        pm = QPixmap(28, 28)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor("#5c6773"), 2.6)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.drawPolyline(QPolygonF([QPointF(9, 12), QPointF(14, 17), QPointF(19, 12)]))
        p.end()
        pm.save(arrow)

        pm = QPixmap(28, 28)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor("#ffffff"), 3.4)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.drawPolyline(QPolygonF([QPointF(7, 14.5), QPointF(12, 19.5), QPointF(21, 9)]))
        p.end()
        pm.save(check)
    except (OSError, RuntimeError):
        return "", ""

    return arrow.replace("\\", "/"), check.replace("\\", "/")

QSS = """
QMainWindow, QWidget#root { background: #eef1f5; }
QLabel { color: #5c6773; font-size: 12px; }
QLabel#hint { color: #6b7480; }

/* 工具条卡片 */
QFrame#toolbar {
    background: #ffffff;
    border: 1px solid #dde2e8;
    border-radius: 8px;
}

QComboBox {
    background: #ffffff; color: #1c2128; border: 1px solid #d0d7de;
    border-radius: 6px; padding: 5px 8px; min-height: 20px;
}
QComboBox:hover { border-color: #0b6bcb; }
QComboBox:focus { border-color: #0b6bcb; }
QComboBox::drop-down { border: none; width: 20px; }
QComboBox::down-arrow { image: url("@ARROW@"); width: 12px; height: 12px; }
QComboBox QAbstractItemView {
    background: #ffffff; color: #1c2128; border: 1px solid #d0d7de;
    selection-background-color: #ddf1ff; selection-color: #0b4f8f;
    outline: none;
}

QPushButton {
    background: #ffffff; color: #24292f; border: 1px solid #d0d7de;
    border-radius: 6px; padding: 6px 16px; font-size: 12px;
}
QPushButton:hover { background: #f4f6f8; border-color: #aeb8c2; }
QPushButton:pressed { background: #eaeef2; }
QPushButton:disabled { color: #a8b1bb; border-color: #e6eaee; background: #f7f8fa; }

QPushButton#btnConnect {
    background: #1f883d; color: #ffffff; border: 1px solid #1a7f37;
    font-weight: 600;
}
QPushButton#btnConnect:hover { background: #1a7f37; border-color: #166b2e; }
QPushButton#btnConnect:pressed { background: #166b2e; }
QPushButton#btnConnect:disabled { background: #b7e0c1; border-color: #b7e0c1; color: #f2fbf5; }

QPushButton#btnDisconnect {
    background: #ffffff; color: #cf222e; border: 1px solid #efc4c7;
}
QPushButton#btnDisconnect:hover { background: #fff5f5; border-color: #cf222e; }
QPushButton#btnDisconnect:pressed { background: #ffe9e9; }
QPushButton#btnDisconnect:disabled { color: #e0b0b4; border-color: #f3dcde; background: #fdfafa; }

QCheckBox { color: #3d444d; font-size: 12px; spacing: 6px; }
QCheckBox::indicator { width: 14px; height: 14px; }
QCheckBox::indicator:unchecked {
    border: 1px solid #b3bcc6; border-radius: 3px; background: #ffffff;
}
QCheckBox::indicator:unchecked:hover { border-color: #1f883d; }
QCheckBox::indicator:checked {
    border: 1px solid #1f883d; border-radius: 3px; background: #1f883d;
    image: url("@CHECK@");
}

/* 输出区：白底近黑字，对比度 16:1 */
QPlainTextEdit {
    background: #ffffff; color: #11161c; border: 1px solid #dde2e8;
    border-radius: 6px; selection-background-color: #b6dcff;
    selection-color: #11161c;
}
/* 日志区：浅灰底深灰字，对比度约 10:1 */
QPlainTextEdit#log {
    background: #f7f9fb; color: #3d444d; border: 1px solid #e3e8ed;
    font-size: 11px;
}

QStatusBar { background: #eef1f5; color: #5c6773; }
QStatusBar::item { border: none; }

QSplitter::handle { background: #dfe4ea; }
QSplitter::handle:hover { background: #c9d2dc; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical {
    background: #c8d0d9; border-radius: 5px; min-height: 26px;
}
QScrollBar::handle:vertical:hover { background: #a7b2bf; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }

QScrollBar:horizontal { background: transparent; height: 10px; margin: 0; }
QScrollBar::handle:horizontal {
    background: #c8d0d9; border-radius: 5px; min-width: 26px;
}
QScrollBar::handle:horizontal:hover { background: #a7b2bf; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: none; }

QToolTip {
    background: #ffffff; color: #1c2128; border: 1px solid #d0d7de;
    padding: 4px 6px;
}
"""


# --------------------------------------------------------------------------
# 跨线程信号桥
# --------------------------------------------------------------------------
class Bridge(QObject):
    log_sig = Signal(str)
    data_sig = Signal(bytes)
    state_sig = Signal(str, str)


# --------------------------------------------------------------------------
# 输出区：批量刷新，避免高频打印卡界面
# --------------------------------------------------------------------------
class OutputView(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setUndoRedoEnabled(False)
        self.setMaximumBlockCount(30000)
        f = QFont("Consolas", 10)
        f.setStyleHint(QFont.Monospace)
        self.setFont(f)
        self.document().setDocumentMargin(6)
        self._pending = []
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._flush)
        self._timer.start(80)

    def feed(self, line):
        self._pending.append(line)
        if len(self._pending) >= 400:
            self._flush()

    def _flush(self):
        if not self._pending:
            return
        text = "\n".join(self._pending)
        self._pending.clear()
        sb = self.verticalScrollBar()
        at_bottom = sb.value() >= sb.maximum() - 8
        self.appendPlainText(text)
        if at_bottom:
            sb.setValue(sb.maximum())

    def clear_all(self):
        self._pending.clear()
        self.clear()


# --------------------------------------------------------------------------
# 主窗口
# --------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("%s %s  ·  %s" % (APP_TITLE, APP_VER, TEAM))
        self.resize(1020, 700)

        self.session = None
        self.state = "idle"
        self._buf = b""
        self._bytes = 0
        self._lines = 0

        self.bridge = Bridge()
        self.bridge.log_sig.connect(self.on_ocd_log)
        self.bridge.data_sig.connect(self.on_rtt_data)
        self.bridge.state_sig.connect(self.on_state)

        self._build_ui()
        self._sync_buttons()
        self._restore_ui()

        if find_openocd() is None:
            self.append_log("[错误] 找不到 openocd 目录，连接会失败")

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(12, 12, 12, 6)
        outer.setSpacing(10)

        # ---- 工具条（白色卡片）----
        bar_card = QFrame()
        bar_card.setObjectName("toolbar")
        bar_card.setFrameShape(QFrame.NoFrame)
        bar = QHBoxLayout(bar_card)
        bar.setContentsMargins(12, 9, 12, 9)
        bar.setSpacing(8)

        bar.addWidget(QLabel("芯片"))
        self.chip_box = QComboBox()
        self.chip_box.addItems([c["name"] for c in CHIPS])
        self.chip_box.setCurrentText(DEFAULT_CHIP)
        self.chip_box.setMinimumWidth(120)
        bar.addWidget(self.chip_box)

        bar.addWidget(QLabel("SWD 速度"))
        self.speed_box = QComboBox()
        self.speed_box.addItems(["%s kHz" % s for s in SPEEDS])
        self.speed_box.setMinimumWidth(100)
        bar.addWidget(self.speed_box)

        bar.addSpacing(6)
        self.btn_connect = QPushButton("连接")
        self.btn_connect.setObjectName("btnConnect")
        self.btn_connect.clicked.connect(self.do_connect)
        bar.addWidget(self.btn_connect)

        self.btn_disconnect = QPushButton("断开")
        self.btn_disconnect.setObjectName("btnDisconnect")
        self.btn_disconnect.clicked.connect(self.do_disconnect)
        bar.addWidget(self.btn_disconnect)

        line = QFrame()
        line.setFrameShape(QFrame.VLine)
        line.setStyleSheet("color: #e1e6eb;")
        bar.addWidget(line)

        self.cb_hex = QCheckBox("HEX")
        self.cb_hex.setToolTip("按十六进制显示原始字节，用来抓包分析")
        self.cb_hex.toggled.connect(self.on_mode_changed)
        bar.addWidget(self.cb_hex)

        self.cb_ts = QCheckBox("时间戳")
        bar.addWidget(self.cb_ts)

        bar.addStretch(1)

        self.btn_clear = QPushButton("清屏")
        self.btn_clear.clicked.connect(self.do_clear)
        bar.addWidget(self.btn_clear)

        self.btn_save = QPushButton("保存")
        self.btn_save.clicked.connect(self.do_save)
        bar.addWidget(self.btn_save)

        outer.addWidget(bar_card)

        # ---- 输出 + 日志 ----
        split = QSplitter(Qt.Vertical)
        split.setChildrenCollapsible(False)

        self.view = OutputView()
        split.addWidget(self.view)

        logwrap = QWidget()
        lv = QVBoxLayout(logwrap)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(2)
        lbl = QLabel("OpenOCD 日志")
        lbl.setObjectName("hint")
        lv.addWidget(lbl)
        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("log")
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(500)
        self.log_view.setFont(QFont("Consolas", 9))
        self.log_view.document().setDocumentMargin(6)
        lv.addWidget(self.log_view)
        split.addWidget(logwrap)

        split.setSizes([550, 168])
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 0)
        outer.addWidget(split, 1)

        # ---- 状态栏 ----
        sb = self.statusBar()
        self.lbl_state = QLabel("未连接")
        self.lbl_stat = QLabel("0 B  ·  0 行")
        self.lbl_stat.setStyleSheet("padding-right: 10px;")
        sb.addWidget(self.lbl_state, 1)
        sb.addPermanentWidget(self.lbl_stat)

        self._stat_timer = QTimer(self)
        self._stat_timer.timeout.connect(self._update_stat)
        self._stat_timer.start(500)

    # ------------------------------------------------------------ 状态同步
    def _sync_buttons(self):
        running = self.state in ("searching", "connected")
        self.btn_connect.setEnabled(not running)
        self.btn_disconnect.setEnabled(running)
        self.chip_box.setEnabled(not running)
        self.speed_box.setEnabled(not running)

    def _restore_ui(self):
        """记住上次选的芯片和速度。"""
        ui = load_ui()
        chip = ui.get("chip")
        if chip in [c["name"] for c in CHIPS]:
            self.chip_box.setCurrentText(chip)
        speed = ui.get("speed")
        if speed in ["%s kHz" % s for s in SPEEDS]:
            self.speed_box.setCurrentText(speed)

    def _update_stat(self):
        port = ""
        if self.session and self.session.port:
            port = "  ·  端口 %d" % self.session.port
        self.lbl_stat.setText(
            "%s  ·  %d 行%s"
            % (self._fmt_bytes(self._bytes), self._lines, port)
        )

    @staticmethod
    def _fmt_bytes(n):
        if n < 1024:
            return "%d B" % n
        if n < 1024 * 1024:
            return "%.1f KB" % (n / 1024.0)
        return "%.1f MB" % (n / 1048576.0)

    # ------------------------------------------------------------- 连接
    def do_connect(self):
        if self.state in ("searching", "connected"):
            return
        chip = get_chip(self.chip_box.currentText())
        speed = self.speed_box.currentText().split()[0]

        self._buf = b""
        self._bytes = 0
        self._lines = 0
        self.log_view.clear()
        self.append_log("[%s] 芯片 %s，速度 %s kHz"
                        % (time.strftime("%H:%M:%S"), chip["name"], speed))
        self.append_log("首次连接会复位一次板子，让固件重新初始化 RTT 控制块")

        self.session = RttSession(
            chip,
            speed,
            log_cb=self.bridge.log_sig.emit,
            data_cb=self.bridge.data_sig.emit,
            state_cb=self.bridge.state_sig.emit,
        )
        self.session.start()

    def do_disconnect(self):
        if self.session:
            self.session.stop()
            self.session = None
        self.state = "idle"
        self.lbl_state.setText("未连接")
        self._sync_buttons()

    # ------------------------------------------------------------- 回调
    def on_state(self, st, msg):
        if st == "searching":
            self.state = "searching"
            self.lbl_state.setText("正在搜索 RTT 控制块…（最多 25 秒）")
            self._sync_buttons()
        elif st == "connected":
            self.state = "connected"
            port = self.session.port if self.session else 0
            self.lbl_state.setText("已连接 127.0.0.1:%d，复位板子开始打印" % port)
            self._sync_buttons()
        elif st == "reconnecting":
            self.lbl_state.setText("通道断开，正在重连…")
        elif st == "failed":
            self.state = "idle"
            self.lbl_state.setText("连接失败")
            self._sync_buttons()
            QMessageBox.warning(
                self, "连接失败",
                "%s\n\n排查顺序：\n"
                "1. Keil 的调试会话是否还连着（会抢占 ST-Link）\n"
                "2. 固件里 SEGGER_RTT.c 是否编译进去了\n"
                "3. 看下面 OpenOCD 日志里是哪一步失败\n"
                "4. 生成的 cfg 在 %s"
                % (msg, CFG_PATH),
            )
            if self.session:
                self.session.stop()
                self.session = None
        elif st == "closed":
            self.state = "idle"
            self.lbl_state.setText("未连接" if not msg else msg)
            self._sync_buttons()
            if msg:
                self.append_log("[断开] %s" % msg)

    def on_ocd_log(self, line):
        self.log_view.appendPlainText(line)
        sb = self.log_view.verticalScrollBar()
        sb.setValue(sb.maximum())
        # 让状态栏显示搜索进度
        if line.startswith("RTT: not in "):
            self.lbl_state.setText("跳过 %s，继续搜索…" % line[len("RTT: not in "):])
        elif line.startswith("RTT: FOUND in "):
            self.lbl_state.setText("找到控制块：%s，正在建立通道…"
                                   % line[len("RTT: FOUND in "):].split("  (")[0])

    def append_log(self, line):
        self.log_view.appendPlainText(line)
        sb = self.log_view.verticalScrollBar()
        sb.setValue(sb.maximum())

    def on_rtt_data(self, chunk):
        self._bytes += len(chunk)
        self._buf += chunk

        while True:
            i = self._buf.find(b"\n")
            if i < 0:
                break
            line = self._buf[:i]
            self._buf = self._buf[i + 1:]
            self._emit_line(line)

        # 长时间没有换行的数据，别一直攒着
        if len(self._buf) > 8192:
            self._emit_line(self._buf)
            self._buf = b""

    def _emit_line(self, raw):
        raw = raw.rstrip(b"\r")
        if self.cb_hex.isChecked():
            text = raw.hex(" ").upper()
        else:
            text = self._decode(raw)
        if self.cb_ts.isChecked():
            text = time.strftime("[%H:%M:%S] ") + text
        self._lines += 1
        self.view.feed(text)

    @staticmethod
    def _decode(raw):
        for enc in ("utf-8", "gbk"):
            try:
                return raw.decode(enc)
            except UnicodeDecodeError:
                continue
        return raw.decode("latin-1")

    # ------------------------------------------------------------- 工具
    def on_mode_changed(self, _checked):
        # 切换显示模式时丢掉半行，避免拼错
        if self._buf:
            self._buf = b""

    def do_clear(self):
        self.view.clear_all()
        self._lines = 0
        self._bytes = 0

    def do_save(self):
        name = time.strftime("rtt_%Y%m%d_%H%M%S.txt")
        path, _ = QFileDialog.getSaveFileName(
            self, "保存打印内容", os.path.join(os.path.expanduser("~"), name),
            "文本文件 (*.txt);;所有文件 (*.*)",
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(self.view.toPlainText())
            self.append_log("[保存] %s" % path)
            self.lbl_state.setText("已保存到 %s" % path)
        except OSError as e:
            QMessageBox.warning(self, "保存失败", str(e))

    # ------------------------------------------------------------- 退出
    def closeEvent(self, ev):
        save_ui({
            "chip": self.chip_box.currentText(),
            "speed": self.speed_box.currentText(),
        })
        if self.session:
            self.session.stop()
            self.session = None
        super().closeEvent(ev)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    arrow, check = make_assets()
    app.setStyleSheet(QSS.replace("@ARROW@", arrow).replace("@CHECK@", check))
    w = MainWindow()
    w.show()

    # 隐藏自测入口：--shot <png> [--auto-connect]
    # 打包后用它验证 openocd 路径、cfg 生成、socket 是否都正常
    args = sys.argv[1:]
    if "--shot" in args:
        i = args.index("--shot")
        png = args[i + 1] if i + 1 < len(args) else "shot.png"
        if "--auto-connect" in args:
            QTimer.singleShot(300, w.btn_connect.click)

        def _finish():
            w.grab().save(png)
            try:
                with open(png + ".txt", "w", encoding="utf-8") as f:
                    f.write("state=%s\nbytes=%d\nlines=%d\nport=%s\n"
                            % (w.state, w._bytes, w._lines,
                               w.session.port if w.session else "-"))
            except OSError:
                pass
            w.close()
            app.quit()

        QTimer.singleShot(16000, _finish)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
