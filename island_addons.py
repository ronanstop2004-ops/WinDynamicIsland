import sys, os, json, math, ctypes, subprocess
from pathlib import Path
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel, QCheckBox, QPushButton, QColorDialog, QApplication
from PyQt6.QtCore import Qt, QTimer, QRectF
from PyQt6.QtGui import QPainter, QColor, QBrush, QPen, QPainterPath, QConicalGradient, QCursor

class IslandEyesWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(34, 16)
        self.blink_progress = 0.0
        self.blinking = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(45)
        self.blink_timer = QTimer(self)
        self.blink_timer.timeout.connect(self.start_blink)
        self.blink_timer.start(3600)

    def start_blink(self):
        self.blinking = True

    def tick(self):
        if self.blinking:
            self.blink_progress += 0.25
            if self.blink_progress >= 2.0:
                self.blink_progress = 0.0
                self.blinking = False
        if self.isVisible():
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cur = QCursor.pos()
        center = self.mapToGlobal(self.rect().center())
        dx = max(-1.0, min(1.0, (cur.x() - center.x()) / 350.0))
        dy = max(-1.0, min(1.0, (cur.y() - center.y()) / 250.0))
        open_ratio = 1.0 - (1.0 - abs(1.0 - self.blink_progress)) if self.blinking else 1.0
        eye_h = max(2.0, 14.5 * open_ratio)
        y_off = (14.5 - eye_h) / 2.0
        for idx, ex in enumerate((5.0, 18.5)):
            p.setBrush(QColor(255, 255, 255, 245))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(ex, 0.8 + y_off, 8.2, eye_h), 4.1, 4.1)
            if open_ratio > 0.35:
                px = ex + 2.1 + dx * 1.6
                py = 3.6 + y_off + dy * 2.6
                p.setBrush(QColor(16, 16, 22))
                p.drawRoundedRect(QRectF(px, py, 4.0, min(6.2, eye_h * 0.62)), 2.0, 2.0)

class OvalBatteryBadge(QWidget):
    def __init__(self, icon_char: str, percent: int | None, name: str, parent=None):
        super().__init__(parent)
        self.icon_char = icon_char
        self.percent = percent
        self.setToolTip(f"{name}: {percent}%" if percent is not None else f"{name} (2.4G)")
        self.setFixedSize(62 if percent is not None else 56, 20)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor(255, 255, 255, 22))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(self.rect(), 9, 9)
        p.setPen(QColor(255, 255, 255))
        f = p.font()
        f.setPointSize(8)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(5, 0, 16, 20), Qt.AlignmentFlag.AlignCenter, self.icon_char)
        if self.percent is None:
            p.drawText(QRectF(21, 0, 32, 20), Qt.AlignmentFlag.AlignCenter, "2.4G")
            return
        bx, by, bw, bh = 22.0, 4.5, 31.0, 11.0
        p.setBrush(QColor(255, 255, 255, 35))
        p.setPen(QPen(QColor(255, 255, 255, 130), 1.0))
        p.drawRoundedRect(QRectF(bx, by, bw, bh), 5.5, 5.5)
        p.setBrush(QColor(255, 255, 255, 160))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(bx + bw + 0.8, by + 3.2, 2.0, 4.6), 1.0, 1.0)
        fill_col = QColor("#EF4444") if self.percent <= 20 else (QColor("#F59E0B") if self.percent <= 45 else QColor("#22C55E"))
        fw = max(4.0, (bw - 2.0) * (self.percent / 100.0))
        p.setBrush(fill_col)
        p.drawRoundedRect(QRectF(bx + 1.0, by + 1.0, fw, bh - 2.0), 4.5, 4.5)
        f.setPointSize(7)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255))
        p.drawText(QRectF(bx, by - 0.5, bw, bh + 1.0), Qt.AlignmentFlag.AlignCenter, f"{self.percent}")

def query_wireless_batteries():
    devices = []
    try:
        cmd = 'Get-PnpDevice -PresentOnly | ForEach-Object { $p = $_ | Get-PnpDeviceProperty -KeyName "{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2" -ErrorAction SilentlyContinue; if ($p -and $p.Data -ne $null) { "$($_.FriendlyName)|$($p.Data)" } }'
        out = subprocess.check_output(["powershell", "-NoProfile", "-Command", cmd], creationflags=0x08000000, timeout=2).decode("utf-8", errors="ignore")
        seen = set()
        for line in out.splitlines():
            if "|" in line:
                name, val = line.strip().rsplit("|", 1)
                if name not in seen and val.isdigit():
                    seen.add(name)
                    low = name.lower()
                    ic = "🎧" if any(k in low for k in ("head", "audio", "pods", "buds", "sound", "jbl", "sony", "hyperx", "razer")) else ("⌨" if "key" in low else "🖱")
                    devices.append((ic, int(val), name))
    except Exception:
        pass
    if not any(d[0] == "🖱" for d in devices):
        devices.insert(0, ("🖱", None, "Wireless Mouse"))
    return devices[:4]

def is_foreground_fullscreen(own_hwnd: int) -> bool:
    try:
        u32 = ctypes.windll.user32
        hwnd = u32.GetForegroundWindow()
        if not hwnd or hwnd == own_hwnd:
            return False
        cls = ctypes.create_unicode_buffer(256)
        u32.GetClassNameW(hwnd, cls, 256)
        if cls.value in ("Progman", "WorkerW", "Shell_TrayWnd"):
            return False
        rect = ctypes.wintypes.RECT()
        u32.GetWindowRect(hwnd, ctypes.byref(rect))
        scr = QApplication.primaryScreen().geometry()
        return (rect.right - rect.left) >= scr.width() and (rect.bottom - rect.top) >= scr.height()
    except Exception:
        return False


from PyQt6.QtCore import QThread, pyqtSignal

class BatteryScannerThread(QThread):
    scanned = pyqtSignal(list)
    def run(self):
        res = query_wireless_batteries()
        self.scanned.emit(res)


import asyncio
from PyQt6.QtGui import QPixmap, QImage

try:
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as MediaManager
    from winrt.windows.storage.streams import DataReader
    HAS_WINRT = True
except Exception:
    HAS_WINRT = False

async def _fetch_media_async():
    if not HAS_WINRT:
        return None
    mgr = await MediaManager.request_async()
    sess = mgr.get_current_session()
    if not sess:
        return None
    pb = sess.get_playback_info()
    is_playing = (pb.playback_status == 4) if pb else False
    props = await sess.try_get_media_properties_async()
    title = props.title if props and props.title else ""
    artist = props.artist if props and props.artist else ""
    thumb_bytes = None
    if props and props.thumbnail:
        try:
            stream = await props.thumbnail.open_read_async()
            size = stream.size
            if size > 0:
                reader = DataReader(stream)
                await reader.load_async(size)
                buf = bytearray(size)
                reader.read_bytes(buf)
                thumb_bytes = bytes(buf)
        except Exception:
            pass
    if not title and not artist:
        return None
    return {"title": title, "artist": artist, "playing": is_playing, "thumb": thumb_bytes}

async def _send_media_cmd_async(cmd: str):
    if not HAS_WINRT:
        return
    mgr = await MediaManager.request_async()
    sess = mgr.get_current_session()
    if not sess:
        return
    if cmd == "prev":
        await sess.try_skip_previous_async()
    elif cmd == "toggle":
        await sess.try_toggle_play_pause_async()
    elif cmd == "next":
        await sess.try_skip_next_async()

def send_media_command(cmd: str):
    try:
        asyncio.run(_send_media_cmd_async(cmd))
    except Exception:
        pass

class MediaScannerThread(QThread):
    media_updated = pyqtSignal(object)
    def run(self):
        try:
            res = asyncio.run(_fetch_media_async())
            self.media_updated.emit(res)
        except Exception:
            self.media_updated.emit(None)
