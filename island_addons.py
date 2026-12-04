import math
import sys, os, json, math, ctypes, subprocess
from pathlib import Path
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel, QCheckBox, QPushButton, QColorDialog, QApplication
from PyQt6.QtCore import Qt, QTimer, QRectF
from PyQt6.QtGui import QPainter, QColor, QBrush, QPen, QPainterPath, QConicalGradient, QCursor

import random, math

class IslandEyesWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(38, 18)
        self._blink = 0.0
        self._blink_dir = 0
        self._off_x = 0.0
        self._off_y = 0.0
        self._mode = "normal"
        self._emotion = "normal"
        self._emo_ticks = 0
        self._phase = 0.0
        self._is_playing = False
        self._last_cursor = QCursor.pos()
        self._idle_ticks = 0

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

        self._blink_timer = QTimer(self)
        self._blink_timer.timeout.connect(self._start_blink)
        self._blink_timer.start(3000)

    def set_emotion_mode(self, mode: str):
        self._mode = mode
        if mode in ("love", "happy", "cool", "surprised", "angry", "dance"):
            self._emotion = mode
            self._emo_ticks = 0
        else:
            self._emotion = "normal"
            self._emo_ticks = 120 if mode == "auto" else 0
        self.update()

    def set_media_playing(self, playing: bool):
        self._is_playing = playing

    def _start_blink(self):
        if self._blink_dir == 0 and self._emotion == "normal" and self._idle_ticks < 2800:
            self._blink_dir = 1

    def _tick(self):
        self._phase += 0.06
        pos = QCursor.pos()
        if (pos - self._last_cursor).manhattanLength() > 2:
            self._last_cursor = pos
            self._idle_ticks = 0
        else:
            self._idle_ticks += 1

        is_asleep = (self._idle_ticks >= 2800 and self._mode in ("normal", "auto"))
        if not is_asleep:
            if self._mode in ("love", "happy", "cool", "surprised", "angry", "dance"):
                self._emotion = self._mode
            elif self._mode == "auto":
                if self._emo_ticks > 0:
                    self._emo_ticks -= 1
                    if self._emo_ticks == 0:
                        if self._emotion != "normal":
                            self._emotion = "normal"
                            self._emo_ticks = 1000
                        else:
                            pool = ["love", "happy", "cool", "surprised", "angry", "dance"]
                            if self._is_playing:
                                pool.extend(["dance", "dance"])
                            self._emotion = random.choice(pool)
                            self._emo_ticks = 210
            else:
                self._emotion = "normal"

        if self._blink_dir == 1:
            self._blink += 0.15
            if self._blink >= 1.0:
                self._blink, self._blink_dir = 1.0, -1
        elif self._blink_dir == -1:
            self._blink -= 0.15
            if self._blink <= 0.0:
                self._blink, self._blink_dir = 0.0, 0

        center = self.mapToGlobal(self.rect().center())
        dx = max(-280.0, min(280.0, float(pos.x() - center.x())))
        dy = max(-180.0, min(180.0, float(pos.y() - center.y())))
        self._off_x += ((dx / 280.0) * 2.4 - self._off_x) * 0.14
        self._off_y += ((dy / 180.0) * 1.6 - self._off_y) * 0.14
        self.update()

    def paintEvent(self, event):
        pt = QPainter(self)
        pt.setRenderHint(QPainter.RenderHint.Antialiasing)
        ox, oy = self._off_x, self._off_y

        if self._idle_ticks >= 2800 and self._mode in ("normal", "auto"):
            pt.setPen(QPen(QColor(255, 255, 255, 200), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            pt.drawLine(QRectF(6.0, 10.5, 7.0, 0.0).topLeft(), QRectF(6.0, 10.5, 7.0, 0.0).bottomRight())
            pt.drawLine(QRectF(19.0, 10.5, 7.0, 0.0).topLeft(), QRectF(19.0, 10.5, 7.0, 0.0).bottomRight())
            f = self.font(); f.setPointSize(7); pt.setFont(f)
            pt.drawText(27, 8, "zZ")
            return

        if self._emotion == "dance":
            sway_x = math.sin(self._phase) * 1.8
            bob_l = math.sin(self._phase * 2.0) * 1.3
            bob_r = math.sin(self._phase * 2.0 + math.pi) * 1.3
            pt.setPen(QPen(QColor("#FFFFFF"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for idx, bx in enumerate((5.5 + sway_x, 19.5 + sway_x)):
                by = 9.2 + (bob_l if idx == 0 else bob_r)
                pt.drawLine(QRectF(bx, by + 2.0, 4.3, -5.0).topLeft(), QRectF(bx, by + 2.0, 4.3, -5.0).bottomRight())
                pt.drawLine(QRectF(bx + 4.3, by - 3.0, 4.3, 5.0).topLeft(), QRectF(bx + 4.3, by - 3.0, 4.3, 5.0).bottomRight())
            ny = 7.0 - abs(math.sin(self._phase * 1.5)) * 4.0
            pt.setPen(QColor("#38BDF8"))
            f = self.font(); f.setPointSize(8); pt.setFont(f)
            pt.drawText(int(30 + sway_x * 0.5), int(ny + 5), "♪")
            return

        if self._emotion == "love":
            pt.setPen(Qt.PenStyle.NoPen)
            pt.setBrush(QColor("#F43F5E"))
            for bx in (4.5 + ox * 0.7, 19.5 + ox * 0.7):
                by = 3.8 + oy * 0.7
                pt.drawEllipse(QRectF(bx, by, 5.2, 5.2))
                pt.drawEllipse(QRectF(bx + 4.0, by, 5.2, 5.2))
                path = QPainterPath()
                path.moveTo(bx + 0.2, by + 3.6); path.lineTo(bx + 9.0, by + 3.6); path.lineTo(bx + 4.6, by + 9.6); path.closeSubpath()
                pt.drawPath(path)
            return

        if self._emotion == "happy":
            pt.setPen(QPen(QColor("#FFFFFF"), 2.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for bx in (5.5 + ox * 0.7, 19.5 + ox * 0.7):
                by = 9.0 + oy * 0.7
                pt.drawLine(QRectF(bx, by + 2.0, 4.2, -5.0).topLeft(), QRectF(bx, by + 2.0, 4.2, -5.0).bottomRight())
                pt.drawLine(QRectF(bx + 4.2, by - 3.0, 4.2, 5.0).topLeft(), QRectF(bx + 4.2, by - 3.0, 4.2, 5.0).bottomRight())
            return

        if self._emotion == "cool":
            pt.setPen(QPen(QColor("#E5E7EB"), 1.3))
            pt.setBrush(QColor("#09090B"))
            pt.drawRoundedRect(QRectF(3.0 + ox * 0.7, 4.0 + oy * 0.7, 12.0, 8.0), 2.5, 2.5)
            pt.drawRoundedRect(QRectF(19.0 + ox * 0.7, 4.0 + oy * 0.7, 12.0, 8.0), 2.5, 2.5)
            pt.drawLine(QRectF(15.0 + ox * 0.7, 7.0 + oy * 0.7, 4.0, 0.0).topLeft(), QRectF(15.0 + ox * 0.7, 7.0 + oy * 0.7, 4.0, 0.0).bottomRight())
            pt.setPen(QPen(QColor(255, 255, 255, 150), 1.1))
            pt.drawLine(QRectF(5.0 + ox * 0.7, 5.8 + oy * 0.7, 4.0, 3.2).topLeft(), QRectF(5.0 + ox * 0.7, 5.8 + oy * 0.7, 4.0, 3.2).bottomRight())
            pt.drawLine(QRectF(21.0 + ox * 0.7, 5.8 + oy * 0.7, 4.0, 3.2).topLeft(), QRectF(21.0 + ox * 0.7, 5.8 + oy * 0.7, 4.0, 3.2).bottomRight())
            return

        ew = 8.4 if self._emotion == "surprised" else 7.6
        base_h = 12.6 if self._emotion == "surprised" else 11.4
        eh = max(2.2, base_h * (1.0 - self._blink * 0.86))
        pw = 4.0 if self._emotion == "surprised" else 3.8
        ph = max(1.6, (6.2 if self._emotion == "surprised" else 5.8) * (1.0 - self._blink * 0.86))

        for bx in (5.2, 19.2):
            wx = bx + ox * 0.35
            wy = 3.2 + oy * 0.35 + (base_h - eh) / 2.0
            pt.setPen(Qt.PenStyle.NoPen)
            pt.setBrush(QColor(255, 255, 255, 245))
            pt.drawRoundedRect(QRectF(wx, wy, ew, eh), ew / 2.0, ew / 2.0)
            px = wx + (ew - pw) / 2.0 + ox * 0.65
            py = wy + (eh - ph) / 2.0 + oy * 0.65
            pt.setBrush(QColor("#0B0B10"))
            pt.drawRoundedRect(QRectF(px, py, pw, ph), pw / 2.0, pw / 2.0)

        if self._emotion == "angry":
            pt.setPen(QPen(QColor("#F87171"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            pt.drawLine(QRectF(4.5 + ox * 0.4, 2.2 + oy * 0.4, 8.5, 2.8).topLeft(), QRectF(4.5 + ox * 0.4, 2.2 + oy * 0.4, 8.5, 2.8).bottomRight())
            pt.drawLine(QRectF(27.5 + ox * 0.4, 2.2 + oy * 0.4, -8.5, 2.8).topLeft(), QRectF(27.5 + ox * 0.4, 2.2 + oy * 0.4, -8.5, 2.8).bottomRight())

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
import psutil

def format_speed(bps: float) -> str:
    if bps >= 1024 * 1024:
        return f"{bps / (1024 * 1024):.1f} MB/s"
    return f"{int(bps / 1024)} KB/s"

class DownloadScannerThread(QThread):
    dl_updated = pyqtSignal(object)

    def __init__(self, prev_sizes: dict, parent=None):
        super().__init__(parent)
        self.prev_sizes = prev_sizes

    def run(self):
        try:
            roots = [
                Path(os.path.expanduser("~")) / "Downloads",
                Path(r"D:\Downloads"),
                Path(r"D:\Загрузки"),
                Path(os.path.expanduser("~")) / "Desktop",
            ]
            exts = (".crdownload", ".part", ".opdownload", ".!ut", ".zona", ".download")
            active_file = None
            new_sizes = {}
            best_speed = 0.0

            for root in roots:
                if not root.exists():
                    continue
                for f in root.iterdir():
                    if not f.is_file():
                        continue
                    low = f.name.lower()
                    if any(low.endswith(e) for e in exts):
                        try:
                            sz = f.stat().st_size
                            key = str(f)
                            new_sizes[key] = sz
                            old_sz = self.prev_sizes.get(key, sz)
                            spd = max(0.0, (sz - old_sz) / 1.5)
                            if active_file is None or spd >= best_speed:
                                best_speed = spd
                                clean_name = f.stem
                                active_file = {"name": clean_name, "speed": spd, "path": str(root)}
                        except Exception:
                            pass

            # Если временного файла нет, проверяем активный сетевой процесс (Steam / Zona / Браузер)
            app_name = None
            if active_file is None:
                watch = {
                    "steam.exe": "Steam Download",
                    "zona.exe": "Zona Torrent",
                    "qbittorrent.exe": "qBittorrent",
                    "utorrent.exe": "uTorrent",
                    
                    
                    
                    
                }
                for p in psutil.process_iter(["name"]):
                    nm = (p.info.get("name") or "").lower()
                    if nm in watch:
                        app_name = watch[nm]
                        if nm in ("steam.exe", "zona.exe", "qbittorrent.exe"):
                            break

            self.dl_updated.emit({
                "file": active_file,
                "app": app_name,
                "sizes": new_sizes
            })
        except Exception:
            self.dl_updated.emit(None)
