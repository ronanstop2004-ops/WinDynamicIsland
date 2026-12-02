import sys
import os
import json
import shutil
import winreg
import subprocess
import ctypes
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QScrollArea, QFrame, QMenu, QFileDialog,
    QSystemTrayIcon, QFileIconProvider, QGridLayout,
    QDialog, QSlider, QColorDialog, QCheckBox, QFormLayout
)
from PyQt6.QtCore import (
    Qt, QPropertyAnimation, QEasingCurve, QRect, QTimer,
    QFileInfo, QSize, QTime, QPoint, QThread, pyqtSignal
)
from PyQt6.QtGui import (
    QIcon, QPainter, QColor, QBrush, QPen, QAction,
    QPixmap, QPainterPath
)

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

APP_NAME = "WinDynamicIsland"
CONFIG_DIR = Path(os.getenv("APPDATA")) / APP_NAME
VAULT_DIR = CONFIG_DIR / "vault"
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULT_SETTINGS = {
    "compact_w": 220,
    "compact_h": 34,
    "expanded_w": 620,
    "expanded_h": 300,
    "bg_color": "#0F0F13",
    "opacity": 215,
    "accent_color": "#38BDF8",
    "show_mouse": True,
    "show_stats": True,
    "pos_x": None,
    "pos_y": 8
}


def query_mouse_battery():
    """Пытается получить заряд мышки Attack Shark X3 через PnP / HID 2.4GHz."""
    # 1. Проверка через PowerShell PnP (работает для BT и некоторых 2.4G драйверов)
    try:
        ps_cmd = (
            "Get-PnpDevice | Where-Object { $_.Status -eq 'OK' -and ($_.FriendlyName -match 'Attack|Shark|2\.4G|Gaming Mouse|HID-compliant mouse') } | "
            "ForEach-Object { $p = Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName '{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2' -ErrorAction SilentlyContinue; "
            "if ($p -and $p.Data) { $p.Data } }"
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_cmd],
            capture_output=True, text=True, timeout=2,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        for line in res.stdout.splitlines():
            val = line.strip()
            if val.isdigit() and 0 <= int(val) <= 100:
                return f"{int(val)}%"
    except Exception:
        pass

    # 2. Проверка через системный hid.dll по vendor-интерфейсам Attack Shark / Compx / Beken
    try:
        setupapi = ctypes.windll.setupapi
        hid = ctypes.windll.hid
        kernel32 = ctypes.windll.kernel32

        class GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", ctypes.c_ulong),
                ("Data2", ctypes.c_ushort),
                ("Data3", ctypes.c_ushort),
                ("Data4", ctypes.c_ubyte * 8)
            ]

        class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
            _fields_ = [
                ("cbSize", ctypes.c_ulong),
                ("InterfaceClassGuid", GUID),
                ("Flags", ctypes.c_ulong),
                ("Reserved", ctypes.c_void_p)
            ]

        class HIDD_ATTRIBUTES(ctypes.Structure):
            _fields_ = [
                ("Size", ctypes.c_ulong),
                ("VendorID", ctypes.c_ushort),
                ("ProductID", ctypes.c_ushort),
                ("VersionNumber", ctypes.c_ushort)
            ]

        hid_guid = GUID()
        hid.HidD_GetHidGuid(ctypes.byref(hid_guid))
        dev_info = setupapi.SetupDiGetClassDevsW(ctypes.byref(hid_guid), None, None, 0x12)
        if dev_info and dev_info != -1:
            iface_data = SP_DEVICE_INTERFACE_DATA()
            iface_data.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DATA)
            idx = 0
            known_vids = {0x1D57, 0x25A7, 0x3554, 0x248A, 0x0461, 0x3151}
            found_dongle = False
            while setupapi.SetupDiEnumDeviceInterfaces(dev_info, None, ctypes.byref(hid_guid), idx, ctypes.byref(iface_data)):
                idx += 1
                req_size = ctypes.c_ulong(0)
                setupapi.SetupDiGetDeviceInterfaceDetailW(dev_info, ctypes.byref(iface_data), None, 0, ctypes.byref(req_size), None)
                if req_size.value == 0:
                    continue
                buf = ctypes.create_string_buffer(req_size.value)
                ctypes.cast(buf, ctypes.POINTER(ctypes.c_ulong))[0] = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
                if setupapi.SetupDiGetDeviceInterfaceDetailW(dev_info, ctypes.byref(iface_data), buf, req_size.value, None, None):
                    path_ptr = ctypes.c_wchar_p(ctypes.addressof(buf) + 4)
                    handle = kernel32.CreateFileW(path_ptr, 0xC0000000, 3, None, 3, 0, None)
                    if handle == -1:
                        handle = kernel32.CreateFileW(path_ptr, 0, 3, None, 3, 0, None)
                    if handle != -1:
                        attrs = HIDD_ATTRIBUTES()
                        attrs.Size = ctypes.sizeof(HIDD_ATTRIBUTES)
                        if hid.HidD_GetAttributes(handle, ctypes.byref(attrs)):
                            if attrs.VendorID in known_vids:
                                found_dongle = True
                                for rep_id in (0x04, 0x08, 0x02):
                                    feat = ctypes.create_string_buffer(65)
                                    feat[0] = rep_id
                                    if hid.HidD_GetFeature(handle, feat, 65):
                                        for b in feat.raw[1:10]:
                                            if 1 <= b <= 100:
                                                kernel32.CloseHandle(handle)
                                                setupapi.SetupDiDestroyDeviceInfoList(dev_info)
                                                return f"{b}%"
                        kernel32.CloseHandle(handle)
            setupapi.SetupDiDestroyDeviceInfoList(dev_info)
            if found_dongle:
                return "2.4G"
    except Exception:
        pass

    return "2.4G"


class HardwareWorker(QThread):
    updated = pyqtSignal(str, str)

    def run(self):
        while not self.isInterruptionRequested():
            bat = query_mouse_battery()
            stats = ""
            if HAS_PSUTIL:
                cpu = int(psutil.cpu_percent(interval=0.4))
                ram = int(psutil.virtual_memory().percent)
                stats = f"CPU {cpu}%  RAM {ram}%"
            self.updated.emit(bat, stats)
            for _ in range(50):
                if self.isInterruptionRequested():
                    return
                self.msleep(100)


class SettingsDialog(QDialog):
    def __init__(self, island):
        super().__init__(island)
        self.island = island
        self.setWindowTitle("Настройки Dynamic Island")
        self.setFixedWidth(360)
        self.setStyleSheet("""
            QDialog {
                background-color: #16161B;
                color: #F3F4F6;
                font-family: 'Segoe UI';
            }
            QLabel { color: #E5E7EB; font-size: 12px; }
            QPushButton {
                background-color: #272730;
                color: #F3F4F6;
                border: 1px solid #3A3A46;
                border-radius: 8px;
                padding: 6px 12px;
                font-size: 12px;
            }
            QPushButton:hover { background-color: #353542; }
            QSlider::groove:horizontal {
                height: 6px;
                background: #2A2A34;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background: #38BDF8;
                width: 14px;
                margin: -4px 0;
                border-radius: 7px;
            }
        """)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        s = self.island.settings

        self.sl_comp_w = self._make_slider(150, 360, s["compact_w"])
        self.sl_exp_w = self._make_slider(420, 960, s["expanded_w"])
        self.sl_exp_h = self._make_slider(200, 560, s["expanded_h"])
        self.sl_opacity = self._make_slider(100, 255, s["opacity"])

        form.addRow("Ширина (свёрнут):", self.sl_comp_w)
        form.addRow("Ширина (раскрыт):", self.sl_exp_w)
        form.addRow("Высота (раскрыт):", self.sl_exp_h)
        form.addRow("Прозрачность фона:", self.sl_opacity)

        self.btn_bg = QPushButton(f"Цвет фона ({s['bg_color']})")
        self.btn_bg.clicked.connect(self.pick_bg_color)
        form.addRow("Фон острова:", self.btn_bg)

        self.btn_acc = QPushButton(f"Акцентный цвет ({s['accent_color']})")
        self.btn_acc.clicked.connect(self.pick_accent_color)
        form.addRow("Цвет акцента:", self.btn_acc)

        self.chk_mouse = QCheckBox("Показывать значок мышки")
        self.chk_mouse.setChecked(s["show_mouse"])
        form.addRow("", self.chk_mouse)

        self.chk_stats = QCheckBox("Показывать CPU / RAM")
        self.chk_stats.setChecked(s["show_stats"])
        form.addRow("", self.chk_stats)

        layout.addLayout(form)

        btn_row = QHBoxLayout()
        btn_reset = QPushButton("Сброс")
        btn_reset.clicked.connect(self.reset_defaults)
        btn_close = QPushButton("Готово")
        btn_close.setStyleSheet("background-color: #0284C7; border: none; font-weight: 600;")
        btn_close.clicked.connect(self.accept)

        btn_row.addWidget(btn_reset)
        btn_row.addStretch()
        btn_row.addWidget(btn_close)
        layout.addLayout(btn_row)

        for sl in (self.sl_comp_w, self.sl_exp_w, self.sl_exp_h, self.sl_opacity):
            sl.valueChanged.connect(self.apply_live)
        self.chk_mouse.toggled.connect(self.apply_live)
        self.chk_stats.toggled.connect(self.apply_live)

    def _make_slider(self, mn, mx, val):
        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(mn, mx)
        sl.setValue(val)
        return sl

    def pick_bg_color(self):
        c = QColorDialog.getColor(QColor(self.island.settings["bg_color"]), self, "Выберите цвет фона")
        if c.isValid():
            self.island.settings["bg_color"] = c.name()
            self.btn_bg.setText(f"Цвет фона ({c.name()})")
            self.apply_live()

    def pick_accent_color(self):
        c = QColorDialog.getColor(QColor(self.island.settings["accent_color"]), self, "Выберите акцентный цвет")
        if c.isValid():
            self.island.settings["accent_color"] = c.name()
            self.btn_acc.setText(f"Акцентный цвет ({c.name()})")
            self.apply_live()

    def apply_live(self):
        s = self.island.settings
        s["compact_w"] = self.sl_comp_w.value()
        s["expanded_w"] = self.sl_exp_w.value()
        s["expanded_h"] = self.sl_exp_h.value()
        s["opacity"] = self.sl_opacity.value()
        s["show_mouse"] = self.chk_mouse.isChecked()
        s["show_stats"] = self.chk_stats.isChecked()
        self.island.apply_settings_live()

    def reset_defaults(self):
        pos_x = self.island.settings.get("pos_x")
        pos_y = self.island.settings.get("pos_y", 8)
        self.island.settings.update(DEFAULT_SETTINGS)
        self.island.settings["pos_x"] = pos_x
        self.island.settings["pos_y"] = pos_y
        s = self.island.settings
        self.sl_comp_w.setValue(s["compact_w"])
        self.sl_exp_w.setValue(s["expanded_w"])
        self.sl_exp_h.setValue(s["expanded_h"])
        self.sl_opacity.setValue(s["opacity"])
        self.chk_mouse.setChecked(s["show_mouse"])
        self.chk_stats.setChecked(s["show_stats"])
        self.btn_bg.setText(f"Цвет фона ({s['bg_color']})")
        self.btn_acc.setText(f"Акцентный цвет ({s['accent_color']})")
        self.apply_live()


class IslandItemWidget(QPushButton):
    def __init__(self, index: int, entry: dict, icon: QIcon, parent_island):
        super().__init__()
        self.index = index
        self.entry = entry
        self.item_name = entry["name"]
        self.item_path = entry["path"]
        self.parent_island = parent_island
        self.drag_start_pos = None

        self.setFixedSize(82, 80)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"{self.item_name}\n{self.item_path}")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 6, 4, 4)
        layout.setSpacing(4)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_label = QLabel()
        icon_label.setFixedSize(36, 36)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setPixmap(icon.pixmap(QSize(34, 34)))
        icon_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        short_name = self.item_name if len(self.item_name) <= 10 else self.item_name[:9] + "…"
        text_label = QLabel(short_name)
        text_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        text_label.setStyleSheet(
            "color: #E5E7EB; font-size: 10px; font-weight: 500; background: transparent;"
        )
        text_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        layout.addWidget(icon_label, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(text_label, alignment=Qt.AlignmentFlag.AlignCenter)

        self.setStyleSheet("""
            QPushButton {
                background-color: rgba(255, 255, 255, 14);
                border: none;
                border-radius: 14px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 34);
            }
            QPushButton:pressed {
                background-color: rgba(255, 255, 255, 22);
            }
        """)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_start_pos = event.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (
            event.buttons() & Qt.MouseButton.LeftButton
            and self.drag_start_pos is not None
            and (event.pos() - self.drag_start_pos).manhattanLength() > 14
        ):
            self.parent_island.start_item_reorder(self.index)
            self.drag_start_pos = None
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self.parent_island.reordering_index is not None:
                self.parent_island.finish_item_reorder(self.index)
                return
            if self.rect().contains(event.pos()):
                self.launch_item()
        super().mouseReleaseEvent(event)

    def launch_item(self):
        try:
            if os.path.exists(self.item_path):
                os.startfile(self.item_path)
                self.parent_island.collapse_island()
            else:
                self.parent_island.remove_item(self.item_path)
        except Exception as e:
            print(f"Ошибка запуска {self.item_path}: {e}")

    def contextMenuEvent(self, event):
        self.parent_island.menu_open = True
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #1C1C21;
                color: #F3F4F6;
                border: 1px solid #32323A;
                border-radius: 10px;
                padding: 4px;
            }
            QMenu::item {
                padding: 6px 16px;
                border-radius: 6px;
            }
            QMenu::item:selected {
                background-color: #3B82F6;
            }
        """)

        open_action = menu.addAction("Открыть")
        locate_action = menu.addAction("Показать в проводнике")

        cat_menu = menu.addMenu("Категория")
        cat_mc = cat_menu.addAction("Minecraft и моды")
        cat_dir = cat_menu.addAction("Папки")
        cat_all = cat_menu.addAction("Общее")

        menu.addSeparator()
        remove_action = menu.addAction("Убрать с острова")

        action = menu.exec(event.globalPos())
        self.parent_island.menu_open = False

        if action == open_action:
            self.launch_item()
        elif action == locate_action:
            if os.path.exists(self.item_path):
                subprocess.Popen(f'explorer /select,"{os.path.normpath(self.item_path)}"')
                self.parent_island.collapse_island()
        elif action == cat_mc:
            self.parent_island.set_item_category(self.item_path, "mc")
        elif action == cat_dir:
            self.parent_island.set_item_category(self.item_path, "dir")
        elif action == cat_all:
            self.parent_island.set_item_category(self.item_path, "all")
        elif action == remove_action:
            self.parent_island.remove_item(self.item_path)

        QTimer.singleShot(400, self.parent_island.check_mouse_leave)


class DynamicIsland(QWidget):
    def __init__(self):
        super().__init__()
        self.icon_provider = QFileIconProvider()
        self.items = []
        self.settings = dict(DEFAULT_SETTINGS)
        self.current_category = "all"
        self.is_expanded = False
        self.menu_open = False
        self.reordering_index = None
        self.dragging_window = False
        self.drag_offset = QPoint()

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAcceptDrops(True)

        self.load_config()
        self.init_ui()
        self.setup_tray()

        screen = QApplication.primaryScreen().geometry()
        cw = self.settings["compact_w"]
        ch = self.settings["compact_h"]
        px = self.settings["pos_x"] if self.settings["pos_x"] is not None else (screen.width() - cw) // 2
        py = self.settings["pos_y"]
        self.setGeometry(px, py, cw, ch)

        self.anim = QPropertyAnimation(self, b"geometry")
        self.anim.setDuration(240)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.collapse_timer = QTimer(self)
        self.collapse_timer.setSingleShot(True)
        self.collapse_timer.timeout.connect(self.check_mouse_leave)

        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self.update_clock)
        self.clock_timer.start(1000)
        self.update_clock()

        self.hw_worker = HardwareWorker(self)
        self.hw_worker.updated.connect(self.on_hw_updated)
        self.hw_worker.start()

    def init_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(14, 6, 14, 12)
        self.main_layout.setSpacing(8)

        # Верхняя строка (зона перетаскивания окна)
        self.compact_bar = QWidget()
        self.compact_bar.setCursor(Qt.CursorShape.OpenHandCursor)
        compact_layout = QHBoxLayout(self.compact_bar)
        compact_layout.setContentsMargins(2, 0, 2, 0)
        compact_layout.setSpacing(8)

        self.dot_label = QLabel("●")
        self.clock_label = QLabel("00:00")
        self.clock_label.setStyleSheet(
            "color: #F9FAFB; font-size: 12px; font-weight: 600; background: transparent;"
        )

        self.mouse_label = QLabel("🖱 2.4G")
        self.mouse_label.setStyleSheet(
            "color: #D1D5DB; font-size: 11px; font-weight: 600; background: transparent;"
        )

        self.stats_label = QLabel("")
        self.stats_label.setStyleSheet(
            "color: #9CA3AF; font-size: 10px; font-weight: 600; background: transparent;"
        )

        compact_layout.addWidget(self.dot_label)
        compact_layout.addWidget(self.clock_label)
        compact_layout.addStretch()
        compact_layout.addWidget(self.mouse_label)
        compact_layout.addStretch()
        compact_layout.addWidget(self.stats_label)

        self.main_layout.addWidget(self.compact_bar)

        # Раскрытая область
        self.expanded_container = QWidget()
        self.expanded_container.hide()
        exp_layout = QVBoxLayout(self.expanded_container)
        exp_layout.setContentsMargins(0, 2, 0, 0)
        exp_layout.setSpacing(8)

        # Панель категорий и кнопок
        toolbar = QHBoxLayout()
        toolbar.setSpacing(6)

        self.cat_buttons = {}
        for key, label in (("all", "Всё"), ("mc", "Minecraft и моды"), ("dir", "Папки")):
            btn = QPushButton(label)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, k=key: self.switch_category(k))
            self.cat_buttons[key] = btn
            toolbar.addWidget(btn)

        toolbar.addStretch()

        btn_settings = QPushButton("⚙")
        btn_settings.setToolTip("Настройки размера и цвета")
        btn_settings.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_settings.clicked.connect(self.open_settings)

        btn_import = QPushButton("+ Рабочий стол")
        btn_add = QPushButton("+ Файл")
        for b in (btn_settings, btn_import, btn_add):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet("""
                QPushButton {
                    background-color: rgba(255, 255, 255, 18);
                    color: #E5E7EB;
                    border: none;
                    border-radius: 9px;
                    padding: 4px 10px;
                    font-size: 10px;
                    font-weight: 600;
                }
                QPushButton:hover {
                    background-color: rgba(255, 255, 255, 36);
                }
            """)

        btn_import.clicked.connect(self.import_desktop)
        btn_add.clicked.connect(self.add_via_dialog)

        toolbar.addWidget(btn_settings)
        toolbar.addWidget(btn_import)
        toolbar.addWidget(btn_add)
        exp_layout.addLayout(toolbar)

        # Сетка ярлыков
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setStyleSheet("""
            QScrollArea { background: transparent; }
            QScrollBar:vertical { background: transparent; width: 4px; }
            QScrollBar::handle:vertical { background: rgba(255, 255, 255, 50); border-radius: 2px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
        """)

        self.grid_widget = QWidget()
        self.grid_widget.setStyleSheet("background: transparent;")
        self.grid_layout = QGridLayout(self.grid_widget)
        self.grid_layout.setContentsMargins(2, 2, 2, 2)
        self.grid_layout.setSpacing(8)
        self.grid_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)

        self.scroll.setWidget(self.grid_widget)
        exp_layout.addWidget(self.scroll)

        self.main_layout.addWidget(self.expanded_container)
        self.apply_settings_live(resize_now=False)
        self.update_category_styles()
        self.refresh_grid()

    def apply_settings_live(self, resize_now=True):
        s = self.settings
        acc = s["accent_color"]
        self.dot_label.setStyleSheet(f"color: {acc}; font-size: 9px; background: transparent;")
        self.mouse_label.setVisible(s["show_mouse"])
        self.stats_label.setVisible(s["show_stats"] and self.is_expanded)

        if resize_now:
            screen = QApplication.primaryScreen().geometry()
            w = s["expanded_w"] if self.is_expanded else s["compact_w"]
            h = s["expanded_h"] if self.is_expanded else s["compact_h"]
            x = max(6, min(self.x(), screen.width() - w - 6))
            y = max(4, min(self.y(), screen.height() - h - 6))
            self.setGeometry(x, y, w, h)
            self.refresh_grid()
        self.update()

    def open_settings(self):
        self.menu_open = True
        dlg = SettingsDialog(self)
        dlg.exec()
        self.menu_open = False
        self.save_config()
        QTimer.singleShot(300, self.check_mouse_leave)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        rect = self.rect()
        radius = 17.0 if not self.is_expanded else 26.0

        path = QPainterPath()
        path.addRoundedRect(float(rect.x()), float(rect.y()), float(rect.width()), float(rect.height()), radius, radius)

        bg = QColor(self.settings["bg_color"])
        bg.setAlpha(int(self.settings["opacity"]))
        painter.fillPath(path, QBrush(bg))

    def on_hw_updated(self, bat: str, stats: str):
        self.mouse_label.setText(f"🖱 {bat}")
        if bat.endswith("%") and int(bat[:-1]) <= 20:
            self.mouse_label.setStyleSheet("color: #F87171; font-size: 11px; font-weight: 700; background: transparent;")
        else:
            self.mouse_label.setStyleSheet("color: #D1D5DB; font-size: 11px; font-weight: 600; background: transparent;")
        self.stats_label.setText(stats)

    def update_clock(self):
        self.clock_label.setText(QTime.currentTime().toString("HH:mm"))

    def switch_category(self, key: str):
        self.current_category = key
        self.update_category_styles()
        self.refresh_grid()

    def update_category_styles(self):
        for key, btn in self.cat_buttons.items():
            if key == self.current_category:
                btn.setStyleSheet("""
                    QPushButton {
                        background-color: rgba(255, 255, 255, 38);
                        color: #FFFFFF;
                        border: none;
                        border-radius: 9px;
                        padding: 4px 10px;
                        font-size: 10px;
                        font-weight: 600;
                    }
                """)
            else:
                btn.setStyleSheet("""
                    QPushButton {
                        background-color: rgba(255, 255, 255, 12);
                        color: #9CA3AF;
                        border: none;
                        border-radius: 9px;
                        padding: 4px 10px;
                        font-size: 10px;
                        font-weight: 500;
                    }
                    QPushButton:hover { background-color: rgba(255, 255, 255, 24); }
                """)

    def detect_category(self, path: str, name: str) -> str:
        if os.path.isdir(path):
            return "dir"
        low = (name + " " + path).lower()
        mc_words = ("minecraft", "mcreator", "blockbench", "modrinth", "prism", "curseforge", "ember", "fabric", "forge")
        if any(w in low for w in mc_words):
            return "mc"
        return "all"

    def set_item_category(self, path: str, cat: str):
        for item in self.items:
            if os.path.normpath(item["path"]).lower() == os.path.normpath(path).lower():
                item["category"] = cat
                break
        self.save_config()
        self.refresh_grid()

    def start_item_reorder(self, index: int):
        self.reordering_index = index

    def finish_item_reorder(self, target_index: int):
        src = self.reordering_index
        self.reordering_index = None
        if src is None or src == target_index:
            return
        if 0 <= src < len(self.items) and 0 <= target_index < len(self.items):
            item = self.items.pop(src)
            self.items.insert(target_index, item)
            self.save_config()
            self.refresh_grid()

    def refresh_grid(self):
        while self.grid_layout.count():
            child = self.grid_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        filtered = []
        for idx, entry in enumerate(self.items):
            cat = entry.get("category", "all")
            if self.current_category == "all" or cat == self.current_category:
                filtered.append((idx, entry))

        if not filtered:
            hint = QLabel("Перетащи сюда папки, ярлыки или файлы с рабочего стола")
            hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
            hint.setStyleSheet("color: #6B7280; font-size: 12px; padding: 30px; background: transparent;")
            self.grid_layout.addWidget(hint, 0, 0)
            return

        cols = max(3, (self.settings["expanded_w"] - 40) // 90)
        for grid_pos, (real_idx, entry) in enumerate(filtered):
            path = entry["path"]
            icon = self.icon_provider.icon(QFileInfo(path))
            btn = IslandItemWidget(real_idx, entry, icon, self)
            self.grid_layout.addWidget(btn, grid_pos // cols, grid_pos % cols)

    def expand_island(self):
        self.collapse_timer.stop()
        if self.is_expanded or self.dragging_window:
            return
        self.is_expanded = True
        self.expanded_container.show()
        self.stats_label.setVisible(self.settings["show_stats"])

        screen = QApplication.primaryScreen().geometry()
        ew = self.settings["expanded_w"]
        eh = self.settings["expanded_h"]
        cw = self.settings["compact_w"]

        center_x = self.x() + cw // 2
        target_x = max(8, min(center_x - ew // 2, screen.width() - ew - 8))
        target_y = max(4, min(self.y(), screen.height() - eh - 8))

        self.anim.stop()
        self.anim.setStartValue(self.geometry())
        self.anim.setEndValue(QRect(target_x, target_y, ew, eh))
        self.anim.start()
        self.update()

    def collapse_island(self):
        if not self.is_expanded:
            return
        self.is_expanded = False
        self.expanded_container.hide()
        self.stats_label.hide()

        screen = QApplication.primaryScreen().geometry()
        cw = self.settings["compact_w"]
        ch = self.settings["compact_h"]
        ew = self.settings["expanded_w"]

        center_x = self.x() + ew // 2
        target_x = max(8, min(center_x - cw // 2, screen.width() - cw - 8))
        target_y = max(4, min(self.y(), screen.height() - ch - 8))

        self.settings["pos_x"] = target_x
        self.settings["pos_y"] = target_y
        self.save_config()

        self.anim.stop()
        self.anim.setStartValue(self.geometry())
        self.anim.setEndValue(QRect(target_x, target_y, cw, ch))
        self.anim.start()
        self.update()

    def reset_position(self):
        screen = QApplication.primaryScreen().geometry()
        w = self.settings["expanded_w"] if self.is_expanded else self.settings["compact_w"]
        h = self.settings["expanded_h"] if self.is_expanded else self.settings["compact_h"]
        nx = (screen.width() - w) // 2
        ny = 8
        self.move(nx, ny)
        cw = self.settings["compact_w"]
        self.settings["pos_x"] = (screen.width() - cw) // 2
        self.settings["pos_y"] = 8
        self.save_config()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and event.pos().y() <= 36:
            self.dragging_window = True
            self.compact_bar.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.dragging_window and (event.buttons() & Qt.MouseButton.LeftButton):
            new_pos = event.globalPosition().toPoint() - self.drag_offset
            screen = QApplication.primaryScreen().geometry()
            nx = max(4, min(new_pos.x(), screen.width() - self.width() - 4))
            ny = max(4, min(new_pos.y(), screen.height() - self.height() - 4))
            self.move(nx, ny)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.dragging_window and event.button() == Qt.MouseButton.LeftButton:
            self.dragging_window = False
            self.compact_bar.setCursor(Qt.CursorShape.OpenHandCursor)
            cw = self.settings["compact_w"]
            center_x = self.x() + self.width() // 2
            self.settings["pos_x"] = center_x - cw // 2
            self.settings["pos_y"] = self.y()
            self.save_config()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def enterEvent(self, event):
        self.expand_island()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.collapse_timer.start(350)
        super().leaveEvent(event)

    def check_mouse_leave(self):
        if self.menu_open or self.dragging_window:
            return
        if not self.underMouse():
            self.collapse_island()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.expand_island()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        added = False
        for url in urls:
            local_path = url.toLocalFile()
            if local_path and self.add_item(local_path, save=False):
                added = True
        if added:
            self.save_config()
            self.refresh_grid()

    def store_in_vault(self, src_path: str) -> str:
        """Копирует ярлык, файл или папку в защищённое хранилище vault, чтобы не пропадали после очистки рабочего стола."""
        try:
            VAULT_DIR.mkdir(parents=True, exist_ok=True)
            src = Path(src_path)
            if VAULT_DIR in src.parents:
                return str(src)
            dest = VAULT_DIR / src.name
            counter = 1
            while dest.exists():
                dest = VAULT_DIR / f"{src.stem}_{counter}{src.suffix}"
                counter += 1
            if src.is_dir():
                shutil.copytree(src, dest)
            else:
                shutil.copy2(src, dest)
            return str(dest)
        except Exception:
            return os.path.normpath(src_path)

    def add_item(self, path: str, save: bool = True) -> bool:
        norm = os.path.normpath(path)
        name = (
            Path(norm).stem
            if Path(norm).suffix.lower() in (".lnk", ".url", ".exe")
            else Path(norm).name
        )
        if any(i["name"].lower() == name.lower() for i in self.items):
            return False

        stored_path = self.store_in_vault(norm)
        cat = self.detect_category(norm, name)
        self.items.append({"name": name, "path": stored_path, "category": cat})
        if save:
            self.save_config()
            self.refresh_grid()
        return True

    def remove_item(self, path: str):
        norm = os.path.normpath(path).lower()
        for i in self.items:
            if os.path.normpath(i["path"]).lower() == norm:
                try:
                    p = Path(i["path"])
                    if VAULT_DIR in p.parents and p.exists():
                        if p.is_dir():
                            shutil.rmtree(p, ignore_errors=True)
                        else:
                            p.unlink(missing_ok=True)
                except Exception:
                    pass
                break
        self.items = [i for i in self.items if os.path.normpath(i["path"]).lower() != norm]
        self.save_config()
        self.refresh_grid()

    def add_via_dialog(self):
        self.menu_open = True
        files, _ = QFileDialog.getOpenFileNames(self, "Выберите программы или файлы")
        self.menu_open = False
        for f in files:
            self.add_item(f, save=False)
        if files:
            self.save_config()
            self.refresh_grid()

    def import_desktop(self):
        desktop_paths = [
            Path(os.path.expanduser("~")) / "Desktop",
            Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Desktop",
        ]
        added = False
        for desk in desktop_paths:
            if desk.exists():
                for entry in desk.iterdir():
                    if entry.name.lower() == "desktop.ini":
                        continue
                    if self.add_item(str(entry), save=False):
                        added = True
        if added:
            self.save_config()
            self.refresh_grid()

    def load_config(self):
        if CONFIG_FILE.exists():
            try:
                data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    self.items = data
                elif isinstance(data, dict):
                    self.items = data.get("items", [])
                    loaded_s = data.get("settings", {})
                    for k, v in loaded_s.items():
                        if k in self.settings:
                            self.settings[k] = v
            except Exception:
                self.items = []

    def save_config(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        payload = {"items": self.items, "settings": self.settings}
        CONFIG_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def setup_tray(self):
        self.tray = QSystemTrayIcon(self)
        pix = QPixmap(32, 32)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor(15, 15, 19))
        p.setPen(QPen(QColor(56, 189, 248), 2))
        p.drawRoundedRect(2, 8, 28, 16, 8, 8)
        p.end()

        self.tray.setIcon(QIcon(pix))
        self.tray.setToolTip("Dynamic Island")

        tray_menu = QMenu()
        show_act = QAction("Показать / Скрыть остров", self)
        show_act.triggered.connect(lambda: self.setVisible(not self.isVisible()))

        settings_act = QAction("Настройки (размер и цвет)", self)
        settings_act.triggered.connect(self.open_settings)

        center_act = QAction("Вернуть в центр сверху", self)
        center_act.triggered.connect(self.reset_position)

        import_act = QAction("Импортировать рабочий стол", self)
        import_act.triggered.connect(self.import_desktop)

        autostart_act = QAction("Автозапуск с Windows", self)
        autostart_act.setCheckable(True)
        autostart_act.setChecked(self.is_autostart_enabled())
        autostart_act.triggered.connect(self.toggle_autostart)

        quit_act = QAction("Выход", self)
        quit_act.triggered.connect(self.clean_quit)

        tray_menu.addAction(show_act)
        tray_menu.addAction(settings_act)
        tray_menu.addAction(center_act)
        tray_menu.addAction(import_act)
        tray_menu.addSeparator()
        tray_menu.addAction(autostart_act)
        tray_menu.addSeparator()
        tray_menu.addAction(quit_act)

        self.tray.setContextMenu(tray_menu)
        self.tray.show()

    def clean_quit(self):
        if self.hw_worker.isRunning():
            self.hw_worker.requestInterruption()
            self.hw_worker.wait(1000)
        QApplication.instance().quit()

    def is_autostart_enabled(self) -> bool:
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_READ,
            )
            winreg.QueryValueEx(key, APP_NAME)
            winreg.CloseKey(key)
            return True
        except FileNotFoundError:
            return False

    def toggle_autostart(self, enabled: bool):
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_SET_VALUE,
        )
        if enabled:
            exe_path = (
                f'"{sys.executable}" "{os.path.abspath(__file__)}"'
                if not getattr(sys, "frozen", False)
                else f'"{sys.executable}"'
            )
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, exe_path)
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    island = DynamicIsland()
    island.show()
    sys.exit(app.exec())
