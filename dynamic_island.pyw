from PyQt6.QtWidgets import QSpinBox
import sys, os, json, shutil, winreg, ctypes, subprocess
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QScrollArea, QFrame, QMenu, QFileDialog,
    QSystemTrayIcon, QFileIconProvider, QGridLayout, QDialog,
    QSlider, QColorDialog, QCheckBox, QComboBox, QMessageBox
)
from PyQt6.QtCore import Qt, QPropertyAnimation, QEasingCurve, QRect, QTimer, QFileInfo, QSize, QTime
from PyQt6.QtGui import QIcon, QPainter, QColor, QBrush, QPen, QAction, QPixmap, QPainterPath, QImage, QConicalGradient, QCursor
from island_addons import IslandEyesWidget, OvalBatteryBadge, is_foreground_fullscreen, BatteryScannerThread, MediaScannerThread, send_media_command, DownloadScannerThread, format_speed

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

APP_NAME = "WinDynamicIsland"
CONFIG_DIR = Path(os.getenv("APPDATA")) / APP_NAME
VAULT_DIR = CONFIG_DIR / "vault"
CONFIG_FILE = CONFIG_DIR / "config.json"
TRANSLATIONS = {
    "ru": {
        "tab_all": "Всё", "tab_games": "Игры", "tab_folders": "Папки", "tab_clip": "Буфер",
        "btn_desktop": "+ Раб. стол", "btn_file": "+ Файл",
        "hint_empty": "Перетащи сюда папки, ярлыки или файлы с рабочего стола",
        "hint_clip": "История буфера обмена пуста. Скопируй текст или картинку!",
        "ctx_open": "Открыть", "ctx_locate": "Расположение файла",
        "ctx_cat_game": "В категорию «Игры»", "ctx_cat_other": "В категорию «Всё»",
        "ctx_remove": "Убрать с острова", "ctx_bin": "Открыть Корзину",
        "confirm_title": "Убрать элемент",
        "confirm_text": "Убрать «{name}» с острова?\n(Копия в хранилище останется нетронутой)",
        "settings_title": "Настройки Dynamic Island",
        "lbl_lang": "Язык / Language:", "lbl_cw": "Ширина (свёрнут):",
        "lbl_ew": "Ширина (раскрыт):", "lbl_eh": "Высота (раскрыт):",
        "lbl_alpha": "Прозрачность фона:", "lbl_bg": "Фон острова:", "lbl_acc": "Цвет акцента:",
        "btn_bg": "Цвет фона", "btn_acc": "Цвет акцента",
        "chk_mouse": "Овальные батарейки устройств", "chk_sys": "Показывать CPU / RAM",
        "btn_reset": "Сброс", "btn_done": "Готово",
        "tray_toggle": "Показать / Скрыть остров", "tray_center": "Вернуть остров в центр сверху",
        "tray_settings": "Настройки (размер, цвет, язык)", "tray_bin": "Открыть Корзину",
        "tray_autostart": "Автозапуск с Windows", "tray_quit": "Выход",
        "tip_shot": "Скриншот области (Win+Shift+S)", "tip_rec": "Запись видео экрана (Win+Alt+R)",
        "tip_bin": "Открыть Корзину Windows", "tip_set": "Настройки острова",
        "clip_img": "Изображение ({w}x{h})"
    },
    "en": {
        "tab_all": "All", "tab_games": "Games", "tab_folders": "Folders", "tab_clip": "Clipboard",
        "btn_desktop": "+ Desktop", "btn_file": "+ File",
        "hint_empty": "Drag & drop folders, shortcuts, or files from Desktop here",
        "hint_clip": "Clipboard history is empty. Copy any text or image!",
        "ctx_open": "Open", "ctx_locate": "Open File Location",
        "ctx_cat_game": "Move to «Games»", "ctx_cat_other": "Move to «All»",
        "ctx_remove": "Remove from Island", "ctx_bin": "Open Recycle Bin",
        "confirm_title": "Remove Item",
        "confirm_text": "Remove «{name}» from the island?\n(Backup copy in vault stays safe)",
        "settings_title": "Dynamic Island Settings",
        "lbl_lang": "Language / Язык:", "lbl_cw": "Collapsed Width:",
        "lbl_ew": "Expanded Width:", "lbl_eh": "Expanded Height:",
        "lbl_alpha": "Background Opacity:", "lbl_bg": "Island Background:", "lbl_acc": "Accent Color:",
        "btn_bg": "Background Color", "btn_acc": "Accent Color",
        "chk_mouse": "Wireless device batteries", "chk_sys": "Show CPU / RAM stats",
        "btn_reset": "Reset", "btn_done": "Done",
        "tray_toggle": "Show / Hide Island", "tray_center": "Reset Position to Top-Center",
        "tray_settings": "Settings (size, color, language)", "tray_bin": "Open Recycle Bin",
        "tray_autostart": "Start with Windows", "tray_quit": "Exit",
        "tip_shot": "Area Screenshot (Win+Shift+S)", "tip_rec": "Screen Recording (Win+Alt+R)",
        "tip_bin": "Open Windows Recycle Bin", "tip_set": "Island Settings",
        "clip_img": "Image ({w}x{h})"
    }
}
def detect_system_lang() -> str:
    try:
        if (ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0xFF) == 0x19: return "ru"
    except Exception: pass
    return "en"

def send_win_shortcut(vk_mod2: int, vk_key: int):
    u32 = ctypes.windll.user32
    for k, f in ((0x5B, 0), (vk_mod2, 0), (vk_key, 0), (vk_key, 2), (vk_mod2, 2), (0x5B, 2)):
        u32.keybd_event(k, 0, f, 0)

def build_safe_pixmap(path: str, provider: QFileIconProvider, size: int = 36) -> QPixmap:
    p = Path(path)
    if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".bmp", ".webp"):
        img = QImage(str(p))
        if not img.isNull():
            sc = img.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            out = QPixmap(size, size); out.fill(Qt.GlobalColor.transparent)
            pt = QPainter(out); pt.setRenderHint(QPainter.RenderHint.Antialiasing)
            clip = QPainterPath(); clip.addRoundedRect(0, 0, size, size, 8, 8); pt.setClipPath(clip)
            pt.drawImage((size - sc.width()) // 2, (size - sc.height()) // 2, sc); pt.end()
            return out
    pix = provider.icon(QFileInfo(path)).pixmap(QSize(size, size))
    img = pix.toImage(); broken = True
    if not img.isNull() and img.width() > 4:
        nb = sum(1 for y in range(2, img.height()-2, max(1, img.width()//8)) for x in range(2, img.width()-2, max(1, img.width()//8)) if QColor(img.pixel(x, y)).alpha() > 20 and max(QColor(img.pixel(x, y)).red(), QColor(img.pixel(x, y)).green(), QColor(img.pixel(x, y)).blue()) > 12)
        if nb > 2: broken = False
    if broken:
        out = QPixmap(size, size); out.fill(Qt.GlobalColor.transparent)
        pt = QPainter(out); pt.setRenderHint(QPainter.RenderHint.Antialiasing)
        pt.setBrush(QColor(255, 255, 255, 50)); pt.setPen(QPen(QColor(255, 255, 255, 125), 1.4))
        if p.is_dir(): pt.drawRoundedRect(3, 6, 13, 6, 3, 3); pt.drawRoundedRect(3, 9, size - 6, size - 13, 5, 5)
        else: pt.drawRoundedRect(6, 3, size - 12, size - 6, 5, 5)
        pt.end(); return out
    return pix
class IslandItemWidget(QPushButton):
    def __init__(self, idx: int, name: str, path: str, pixmap: QPixmap, parent_island):
        super().__init__()
        self.idx, self.item_name, self.item_path, self.parent_island, self.drag_start_pos = idx, name, path, parent_island, None
        self.setFixedSize(82, 80); self.setCursor(Qt.CursorShape.PointingHandCursor); self.setToolTip(f"{name}\n{path}")
        layout = QVBoxLayout(self); layout.setContentsMargins(4, 6, 4, 4); layout.setSpacing(5)
        icon_label = QLabel(); icon_label.setFixedSize(36, 36); icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter); icon_label.setPixmap(pixmap); icon_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        text_label = QLabel(name if len(name) <= 10 else name[:9] + "…"); text_label.setAlignment(Qt.AlignmentFlag.AlignCenter); text_label.setStyleSheet("color: #FFFFFF; font-size: 11px; font-weight: 700; background: transparent;"); text_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(icon_label, alignment=Qt.AlignmentFlag.AlignCenter); layout.addWidget(text_label, alignment=Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("QPushButton { background-color: rgba(255,255,255,16); border: none; border-radius: 14px; } QPushButton:hover { background-color: rgba(255,255,255,38); }")

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton: self.drag_start_pos = e.position().toPoint()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self.drag_start_pos and (e.buttons() & Qt.MouseButton.LeftButton) and (e.position().toPoint() - self.drag_start_pos).manhattanLength() > 14:
            self.parent_island.start_reorder(self.idx); self.drag_start_pos = None; return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            if self.parent_island.reordering_idx is not None: self.parent_island.finish_reorder(self.idx); return
            if self.drag_start_pos is not None: self.launch_item()
        self.drag_start_pos = None; super().mouseReleaseEvent(e)

    def launch_item(self):
        try:
            if os.path.exists(self.item_path): os.startfile(self.item_path); self.parent_island.collapse_island()
            else: self.parent_island.remove_item(self.item_path, ask=False)
        except Exception: pass

    def contextMenuEvent(self, e):
        self.parent_island.menu_open = True; tr = self.parent_island.tr; menu = QMenu(self)
        menu.setWindowFlags(menu.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        menu.setStyleSheet("QMenu { background-color: #18181D; color: #FFFFFF; border: 1px solid rgba(255,255,255,35); border-radius: 10px; padding: 5px; font-weight: 700; } QMenu::item { padding: 6px 16px; border-radius: 6px; } QMenu::item:selected { background-color: rgba(255,255,255,30); }")
        a1, a2 = menu.addAction(tr("ctx_open")), menu.addAction(tr("ctx_locate")); menu.addSeparator()
        a3, a4 = menu.addAction(tr("ctx_cat_game")), menu.addAction(tr("ctx_cat_other")); menu.addSeparator()
        a5 = menu.addAction(tr("ctx_remove")); act = menu.exec(e.globalPos()); self.parent_island.menu_open = False
        if act == a1: self.launch_item()
        elif act == a2 and os.path.exists(self.item_path): subprocess.Popen(f'explorer /select,"{os.path.normpath(self.item_path)}"'); self.parent_island.collapse_island()
        elif act == a3: self.parent_island.set_item_category(self.item_path, "games")
        elif act == a4: self.parent_island.set_item_category(self.item_path, "other")
        elif act == a5: self.parent_island.remove_item(self.item_path, ask=True)
        QTimer.singleShot(300, self.parent_island.check_mouse_leave)
class SettingsDialog(QDialog):
    def __init__(self, island):
        super().__init__(island)
        self.island = island; tr = island.tr; self.setWindowTitle(tr("settings_title")); self.setFixedSize(375, 495)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowCloseButtonHint)
        self.setStyleSheet("QDialog { background-color: #16161B; color: #FFFFFF; font-weight: 700; } QLabel { color: #FFFFFF; font-size: 12px; font-weight: 700; } QComboBox, QPushButton { background-color: rgba(255,255,255,22); color: #FFFFFF; border: 1px solid rgba(255,255,255,40); border-radius: 8px; padding: 5px 10px; font-weight: 700; } QComboBox QAbstractItemView { background-color: #1E1E24; color: #FFFFFF; } QCheckBox { color: #FFFFFF; font-size: 12px; font-weight: 700; }")
        layout = QVBoxLayout(self); layout.setSpacing(10); layout.setContentsMargins(18, 16, 18, 16)
        rl = QHBoxLayout(); rl.addWidget(QLabel(tr("lbl_lang"))); self.combo_lang = QComboBox(); self.combo_lang.addItem("Русский", "ru"); self.combo_lang.addItem("English", "en"); self.combo_lang.setCurrentIndex(0 if island.settings["lang"] == "ru" else 1); self.combo_lang.currentIndexChanged.connect(self.on_lang); rl.addWidget(self.combo_lang); layout.addLayout(rl)
        self.sl_cw = self.add_sl(layout, tr("lbl_cw"), 110, 240, island.settings["compact_w"])
        self.sl_ew = self.add_sl(layout, tr("lbl_ew"), 440, 880, island.settings["expanded_w"])
        self.sl_eh = self.add_sl(layout, tr("lbl_eh"), 220, 480, island.settings["expanded_h"])
        self.sl_alpha = self.add_sl(layout, tr("lbl_alpha"), 120, 252, island.settings["bg_alpha"])
        for lbl_k, btn_k, attr, fn in (("lbl_bg", "btn_bg", "bg_color", self.pick_bg), ("lbl_acc", "btn_acc", "accent_color", self.pick_acc)):
            r = QHBoxLayout(); r.addWidget(QLabel(tr(lbl_k))); b = QPushButton(f"{tr(btn_k)} ({island.settings[attr]})"); b.clicked.connect(fn); setattr(self, btn_k, b); r.addWidget(b); layout.addLayout(r)
        re = QHBoxLayout()
        self.chk_eyes = QCheckBox("Глазки / Eyes"); self.chk_eyes.setChecked(island.settings.get("show_eyes", True)); self.chk_eyes.stateChanged.connect(self.apply_live)
        self.combo_emo = QComboBox()
        for em_id, em_lbl in (("normal", "Обычные / Normal"), ("auto", "Авто-рандом / Auto"), ("love", "❤️ Сердечки"), ("cool", "😎 Очки"), ("happy", "😊 Счастье"), ("dance", "💃 Танец / Dance"), ("surprised", "😲 Удивление"), ("angry", "😠 Злость")):
            self.combo_emo.addItem(em_lbl, em_id)
        e_idx = self.combo_emo.findData(island.settings.get("eye_mode", "normal"))
        self.combo_emo.setCurrentIndex(e_idx if e_idx >= 0 else 0)
        self.combo_emo.currentIndexChanged.connect(self.apply_live)
        re.addWidget(self.chk_eyes); re.addWidget(self.combo_emo, 1); layout.addLayout(re)
        self.chk_fs = QCheckBox("Скрывать в играх / Auto-hide in games"); self.chk_fs.setChecked(island.settings.get("hide_fullscreen", True)); self.chk_fs.stateChanged.connect(self.apply_live); layout.addWidget(self.chk_fs)
        rg = QHBoxLayout()
        self.chk_glow = QCheckBox("Обводка / Border"); self.chk_glow.setChecked(island.settings.get("glow_border", True)); self.chk_glow.stateChanged.connect(self.apply_live)
        self.chk_anim = QCheckBox("Анимация"); self.chk_anim.setChecked(island.settings.get("anim_border", True)); self.chk_anim.stateChanged.connect(self.apply_live)
        bcol = QPushButton("Цвет"); bcol.clicked.connect(self.pick_bcol); rg.addWidget(self.chk_glow); rg.addWidget(self.chk_anim); rg.addWidget(bcol); layout.addLayout(rg)
        self.chk_mouse = QCheckBox(tr("chk_mouse")); self.chk_mouse.setChecked(island.settings["show_mouse"]); self.chk_mouse.stateChanged.connect(self.apply_live); layout.addWidget(self.chk_mouse)
        self.chk_sys = QCheckBox(tr("chk_sys")); self.chk_sys.setChecked(island.settings["show_sys"]); self.chk_sys.stateChanged.connect(self.apply_live); layout.addWidget(self.chk_sys)
        bot = QHBoxLayout(); br = QPushButton(tr("btn_reset")); br.clicked.connect(self.reset_def); bo = QPushButton(tr("btn_done")); bo.setStyleSheet("background-color: #2563EB; border: none; color: #FFFFFF; font-weight: 700;"); bo.clicked.connect(self.accept); bot.addWidget(br); bot.addStretch(); bot.addWidget(bo); layout.addLayout(bot)

    def add_sl(self, pl, title, mn, mx, val):
        r = QHBoxLayout(); l = QLabel(title); l.setFixedWidth(145); s = QSlider(Qt.Orientation.Horizontal); s.setRange(mn, mx); s.setValue(val); s.valueChanged.connect(self.apply_live); r.addWidget(l); r.addWidget(s); pl.addLayout(r); return s
    def on_lang(self): self.island.settings["lang"] = self.combo_lang.currentData(); self.island.save_config(); self.island.retranslate_ui()
    def pick_bg(self):
        c = QColorDialog.getColor(QColor(self.island.settings["bg_color"]), self)
        if c.isValid(): self.island.settings["bg_color"] = c.name(); self.btn_bg.setText(f"{self.island.tr('btn_bg')} ({c.name()})"); self.apply_live()
    def pick_acc(self):
        c = QColorDialog.getColor(QColor(self.island.settings["accent_color"]), self)
        if c.isValid(): self.island.settings["accent_color"] = c.name(); self.btn_acc.setText(f"{self.island.tr('btn_acc')} ({c.name()})"); self.apply_live()
    def pick_bcol(self):
        c = QColorDialog.getColor(QColor(self.island.settings.get("border_color", "#A855F7")), self)
        if c.isValid(): self.island.settings["border_color"] = c.name(); self.apply_live()
    def apply_live(self):
        s = self.island.settings
        s["compact_w"], s["expanded_w"], s["expanded_h"], s["bg_alpha"] = self.sl_cw.value(), self.sl_ew.value(), self.sl_eh.value(), self.sl_alpha.value()
        s["show_mouse"] = self.chk_mouse.isChecked()
        s["show_sys"] = self.chk_sys.isChecked()
        s["show_eyes"] = self.chk_eyes.isChecked()
        s["hide_fullscreen"] = self.chk_fs.isChecked()
        s["glow_border"] = self.chk_glow.isChecked()
        s["anim_border"] = self.chk_anim.isChecked()
        s["eye_mode"] = self.combo_emo.currentData()
        if hasattr(self, "combo_pmedia"):
            s["pill_media"] = self.combo_pmedia.currentData()
        self.island.apply_settings()
    def reset_def(self):
        lg = self.island.settings["lang"]; self.island.settings = self.island.default_settings(); self.island.settings["lang"] = lg
        self.sl_cw.setValue(self.island.settings["compact_w"]); self.sl_ew.setValue(self.island.settings["expanded_w"]); self.sl_eh.setValue(self.island.settings["expanded_h"]); self.sl_alpha.setValue(self.island.settings["bg_alpha"]); self.apply_live()
class DynamicIsland(QWidget):
    def __init__(self):
        super().__init__()
        self.icon_provider = QFileIconProvider()
        self.items, self.clipboard_history, self.last_clip_sig = [], [], ""
        self.settings = self.default_settings()
        self.current_tab, self.is_expanded, self.is_strip, self.menu_open = "all", False, False, False
        self.reordering_idx, self.drag_offset, self._b_angle = None, None, 0.0
        self._net_prev = psutil.net_io_counters() if HAS_PSUTIL else None
        self._dl_sizes = {}
        self._dl_active = False
        self._dl_done_ticks = 0
        self._shutdown_sec = 0
        self._marquee_txt = ''
        self._marquee_pos = 0
        self._dl_folder = str(Path(os.path.expanduser("~")) / "Downloads")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setAcceptDrops(True)
        VAULT_DIR.mkdir(parents=True, exist_ok=True)
        self.load_config(); self.init_ui(); self.setup_tray()
        scr = QApplication.primaryScreen().geometry()
        cw = max(self.settings["compact_w"], 215 if getattr(self, "_shutdown_sec", 0) > 0 else (146 if self.settings.get("show_eyes", True) else 100))
        sx = self.settings.get("pos_x") if self.settings.get("pos_x") is not None else (scr.width() - cw) // 2
        sy = self.settings.get("pos_y") if self.settings.get("pos_y") is not None else 6
        self.anchor_cx, self.anchor_y = sx + cw // 2, sy
        self.setMinimumHeight(4); self.setGeometry(sx, sy, cw, 34)
        self.geom_anim = QPropertyAnimation(self, b"geometry"); self.geom_anim.setDuration(210); self.geom_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.collapse_timer = QTimer(self); self.collapse_timer.setSingleShot(True); self.collapse_timer.timeout.connect(self.check_mouse_leave)
        self.clock_timer = QTimer(self); self.clock_timer.timeout.connect(self.update_stats); self.clock_timer.start(1000); self.update_stats()
        self.clip_timer = QTimer(self); self.clip_timer.timeout.connect(self.poll_clipboard); self.clip_timer.start(1000)
        self.fx_timer = QTimer(self); self.fx_timer.timeout.connect(self.tick_effects); self.fx_timer.start(60)
        self.fs_timer = QTimer(self); self.fs_timer.timeout.connect(self.check_fs); self.fs_timer.start(1500)
        self.bat_timer = QTimer(self); self.bat_timer.timeout.connect(self.start_bat_scan); self.bat_timer.start(8000); QTimer.singleShot(500, self.start_bat_scan)
        self.media_timer = QTimer(self); self.media_timer.timeout.connect(self.start_media_scan); self.media_timer.start(2200); QTimer.singleShot(300, self.start_media_scan)
        self.dl_timer = QTimer(self); self.dl_timer.timeout.connect(self.start_dl_scan); self.dl_timer.start(1500)
        self.media_dot.setStyleSheet(f"color: {self.settings['accent_color']}; font-size: 10px; font-weight: 700; background: transparent;"); self.eyes_widget.setVisible(self.settings.get("show_eyes", True)); self.eyes_widget.set_emotion_mode(self.settings.get("eye_mode", "normal"))

    def default_settings(self):
        return {"lang": detect_system_lang(), "compact_w": 146, "expanded_w": 600, "expanded_h": 295, "bg_color": "#281423", "bg_alpha": 225, "accent_color": "#A855F7", "show_mouse": True, "show_sys": True, "show_net": True, "show_eyes": True, "eye_mode": "normal", "pill_media": "cover_title", "hide_fullscreen": True, "glow_border": True, "anim_border": True, "border_color": "#A855F7", "pos_x": None, "pos_y": None}
    def tr(self, k): return TRANSLATIONS.get(self.settings.get("lang", "ru"), TRANSLATIONS["ru"]).get(k, k)
    def init_ui(self):
        self.main_layout = QVBoxLayout(self); self.main_layout.setContentsMargins(14, 6, 14, 12); self.main_layout.setSpacing(8)
        self.compact_bar = QWidget(); self.compact_bar.setFixedHeight(22)
        cl = QHBoxLayout(self.compact_bar); cl.setContentsMargins(4, 0, 4, 0); cl.setSpacing(8)
        self.media_dot = QLabel("●"); self.media_dot.setStyleSheet("color: #22C55E; font-size: 10px; font-weight: 700; background: transparent;"); self.media_dot.hide()
        
        
        self.eyes_widget = IslandEyesWidget(self)
        self.clock_label = QLabel("00:00"); self.clock_label.setStyleSheet("color: #FFFFFF; font-size: 13px; font-weight: 800; background: transparent;")
        self.bat_container = QWidget(); self.bat_layout = QHBoxLayout(self.bat_container); self.bat_layout.setContentsMargins(0,0,0,0); self.bat_layout.setSpacing(4); self.bat_container.hide()
        self.dl_pill = QLabel("⬇ 0 MB/s"); self.dl_pill.setStyleSheet("color: #38BDF8; font-size: 11px; font-weight: 800; background: rgba(56,189,248,28); border-radius: 7px; padding: 1px 6px;"); self.dl_pill.hide()
        self.net_label = QLabel("↓ 0 KB/s  ↑ 0 KB/s"); self.net_label.setStyleSheet("color: #93C5FD; font-size: 11px; font-weight: 700; background: rgba(255,255,255,22); border-radius: 7px; padding: 1px 8px;"); self.net_label.hide()
        self.sys_label = QLabel("CPU 0%  RAM 0%"); self.sys_label.setStyleSheet("color: #FFFFFF; font-size: 11px; font-weight: 700; background: rgba(255,255,255,22); border-radius: 7px; padding: 1px 8px;"); self.sys_label.hide()
        cl.addWidget(self.media_dot); cl.addWidget(self.eyes_widget); self.btn_power = QPushButton("⏻")
        self.btn_power.setFixedHeight(22)
        self.btn_power.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_power.setToolTip("Таймер выключения ПК / Shutdown Timer")
        self.btn_power.setStyleSheet("QPushButton { background: rgba(255,255,255,20); color: #E5E7EB; border: none; border-radius: 7px; padding: 1px 7px; font-size: 11px; font-weight: 800; } QPushButton:hover { background: rgba(239,68,68,140); color: #FFFFFF; }")
        self.btn_power.clicked.connect(self.open_shutdown_menu)
        self.btn_power.hide()
        cl.addWidget(self.clock_label); cl.addWidget(self.btn_power); cl.addWidget(self.dl_pill); cl.addStretch(); cl.addWidget(self.bat_container); cl.addStretch(); cl.addWidget(self.net_label); cl.addWidget(self.sys_label)
        self.main_layout.addWidget(self.compact_bar)
        self.expanded_container = QWidget(); self.expanded_container.hide()
        el = QVBoxLayout(self.expanded_container); el.setContentsMargins(0, 2, 0, 0); el.setSpacing(8)
        tb = QHBoxLayout(); tb.setSpacing(5); self.tab_buttons = {}
        for tid in ("all", "games", "folders", "clip"):
            b = QPushButton(); b.setCursor(Qt.CursorShape.PointingHandCursor); b.clicked.connect(lambda ch, t=tid: self.switch_tab(t)); self.tab_buttons[tid] = b; tb.addWidget(b)
        tb.addStretch()
        self.btn_strip, self.btn_shot, self.btn_rec, self.btn_bin, self.btn_set = QPushButton("—"), QPushButton("📸"), QPushButton("🎥"), QPushButton("🗑"), QPushButton("⚙")
        for b in (self.btn_strip, self.btn_shot, self.btn_rec, self.btn_bin, self.btn_set):
            b.setFixedSize(28, 24); b.setCursor(Qt.CursorShape.PointingHandCursor); b.setStyleSheet("QPushButton { background-color: rgba(255,255,255,24); color: #FFFFFF; border: none; border-radius: 8px; font-size: 12px; font-weight: 800; } QPushButton:hover { background-color: rgba(255,255,255,50); }"); tb.addWidget(b)
        self.btn_strip.clicked.connect(self.toggle_strip_mode); self.btn_shot.clicked.connect(self.take_screenshot); self.btn_rec.clicked.connect(self.toggle_recording); self.btn_bin.clicked.connect(self.open_recycle_bin); self.btn_set.clicked.connect(self.open_settings)
        self.btn_imp, self.btn_add = QPushButton(), QPushButton(); self.btn_imp.setMinimumWidth(84); self.btn_add.setMinimumWidth(68)
        for b in (self.btn_imp, self.btn_add):
            b.setCursor(Qt.CursorShape.PointingHandCursor); b.setStyleSheet("QPushButton { background-color: rgba(255,255,255,26); color: #FFFFFF; border: none; border-radius: 8px; padding: 4px 9px; font-size: 11px; font-weight: 700; } QPushButton:hover { background-color: rgba(255,255,255,52); }"); tb.addWidget(b)
        self.btn_imp.clicked.connect(self.import_desktop); self.btn_add.clicked.connect(self.add_via_dialog); el.addLayout(tb)
        self.dl_bar = QPushButton("")
        self.dl_bar.setFixedHeight(32)
        self.dl_bar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.dl_bar.setStyleSheet("QPushButton { background-color: rgba(56,189,248,24); color: #E0F2FE; border: 1px solid rgba(56,189,248,70); border-radius: 10px; padding: 4px 10px; text-align: left; font-size: 11px; font-weight: 800; } QPushButton:hover { background-color: rgba(56,189,248,42); }")
        self.dl_bar.clicked.connect(lambda: os.startfile(self._dl_folder) if os.path.exists(self._dl_folder) else None)
        self.dl_bar.hide()
        el.addWidget(self.dl_bar)

        self.player_bar = QFrame(); self.player_bar.setFixedHeight(42); self.player_bar.setStyleSheet("QFrame { background-color: rgba(255,255,255,18); border-radius: 12px; }"); self.player_bar.hide()
        pl = QHBoxLayout(self.player_bar); pl.setContentsMargins(8, 4, 8, 4); pl.setSpacing(8)
        self.media_cover = QLabel("🎵"); self.media_cover.setFixedSize(32, 32); self.media_cover.setAlignment(Qt.AlignmentFlag.AlignCenter); self.media_cover.setStyleSheet("background-color: rgba(255,255,255,24); border-radius: 8px; font-size: 15px;")
        self.media_info = QLabel(""); self.media_info.setStyleSheet("color: #FFFFFF; font-size: 11px; font-weight: 700; background: transparent;")
        self.btn_mp, self.btn_mt, self.btn_mn = QPushButton("⏮"), QPushButton("⏯"), QPushButton("⏭")
        for mb, cmd in ((self.btn_mp, "prev"), (self.btn_mt, "toggle"), (self.btn_mn, "next")):
            mb.setFixedSize(26, 26); mb.setCursor(Qt.CursorShape.PointingHandCursor); mb.setStyleSheet("QPushButton { background: rgba(255,255,255,24); color: #FFFFFF; border: none; border-radius: 8px; font-size: 12px; font-weight: 700; } QPushButton:hover { background: rgba(255,255,255,48); }"); mb.clicked.connect(lambda ch, c=cmd: send_media_command(c))
        pl.addWidget(self.media_cover); pl.addWidget(self.media_info, 1); pl.addWidget(self.btn_mp); pl.addWidget(self.btn_mt); pl.addWidget(self.btn_mn); el.addWidget(self.player_bar)
        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(True); self.scroll.setFrameShape(QFrame.Shape.NoFrame); self.scroll.setStyleSheet("QScrollArea { background: transparent; } QScrollBar:vertical { background: transparent; width: 5px; } QScrollBar::handle:vertical { background: rgba(255,255,255,70); border-radius: 2px; }")
        self.grid_widget = QWidget(); self.grid_widget.setStyleSheet("background: transparent;"); self.grid_layout = QGridLayout(self.grid_widget); self.grid_layout.setContentsMargins(2,2,2,2); self.grid_layout.setSpacing(8); self.grid_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.scroll.setWidget(self.grid_widget); el.addWidget(self.scroll); self.main_layout.addWidget(self.expanded_container); self.retranslate_ui(); self.update_tab_styles(); self.refresh_grid()
    def retranslate_ui(self):
        for k in ("all", "games", "folders", "clip"): self.tab_buttons[k].setText(self.tr(f"tab_{k}"))
        self.btn_imp.setText(self.tr("btn_desktop")); self.btn_add.setText(self.tr("btn_file"))
        if hasattr(self, "tray"):
            self.act_toggle.setText(self.tr("tray_toggle")); self.act_center.setText(self.tr("tray_center")); self.act_settings.setText(self.tr("tray_settings")); self.act_bin.setText(self.tr("tray_bin")); self.act_auto.setText(self.tr("tray_autostart")); self.act_quit.setText(self.tr("tray_quit"))
        self.refresh_grid()

    def update_tab_styles(self):
        acc = QColor(self.settings["accent_color"])
        for tid, b in self.tab_buttons.items():
            b.setStyleSheet(f"QPushButton {{ background-color: rgba({acc.red()},{acc.green()},{acc.blue()},175); color: #FFFFFF; border: none; border-radius: 8px; padding: 4px 10px; font-size: 11px; font-weight: 800; }}" if tid == self.current_tab else "QPushButton { background-color: rgba(255,255,255,16); color: #E5E7EB; border: none; border-radius: 8px; padding: 4px 10px; font-size: 11px; font-weight: 700; }")

    def switch_tab(self, tid): self.current_tab = tid; self.update_tab_styles(); self.refresh_grid()

    def paintEvent(self, e):
        pt = QPainter(self); pt.setRenderHint(QPainter.RenderHint.Antialiasing); r = self.rect()
        rad = 2.0 if self.is_strip else (17.0 if not self.is_expanded else 26.0)
        path = QPainterPath(); path.addRoundedRect(float(r.x()), float(r.y()), float(r.width()), float(r.height()), rad, rad)
        bg = QColor(self.settings["bg_color"]); bg.setAlpha(155 if self.is_strip else self.settings["bg_alpha"]); pt.fillPath(path, QBrush(bg))
        if self.settings.get("glow_border", True) and not self.is_strip:
            bc = QColor(self.settings.get("border_color", "#A855F7"))
            if self.settings.get("anim_border", True) and self.geom_anim.state() != self.geom_anim.State.Running:
                g = QConicalGradient(float(r.center().x()), float(r.center().y()), self._b_angle)
                g.setColorAt(0.0, QColor(bc.red(), bc.green(), bc.blue(), 230)); g.setColorAt(0.25, QColor(255, 255, 255, 190)); g.setColorAt(0.5, QColor(bc.red(), bc.green(), bc.blue(), 35)); g.setColorAt(1.0, QColor(bc.red(), bc.green(), bc.blue(), 230))
                pt.setPen(QPen(QBrush(g), 1.8))
            else: pt.setPen(QPen(QColor(bc.red(), bc.green(), bc.blue(), 210), 1.8))
            pt.drawPath(path)

    def toggle_strip_mode(self):
        self.collapse_timer.stop(); g = self.geometry(); scr = QApplication.primaryScreen().geometry()
        if not self.is_strip:
            self.is_strip, self.is_expanded = True, False; self.expanded_container.hide(); self.compact_bar.hide(); sw = 130
            tx = max(8, min(scr.width() - sw - 8, self.anchor_cx - sw // 2))
            self.geom_anim.stop(); self.geom_anim.setStartValue(g); self.geom_anim.setEndValue(QRect(tx, self.anchor_y, sw, 4)); self.geom_anim.start()
        else:
            self.is_strip = False; self.compact_bar.show(); self.eyes_widget.setVisible(self.settings.get("show_eyes", True)); self.eyes_widget.set_emotion_mode(self.settings.get("eye_mode", "normal"))
            cw = max(self.settings["compact_w"], 215 if getattr(self, "_shutdown_sec", 0) > 0 else (146 if self.settings.get("show_eyes", True) else 100))
            tx = max(8, min(scr.width() - cw - 8, self.anchor_cx - cw // 2))
            self.geom_anim.stop(); self.geom_anim.setStartValue(g); self.geom_anim.setEndValue(QRect(tx, self.anchor_y, cw, 34)); self.geom_anim.start()
        self.update()

    def tick_effects(self):
        if self.geom_anim.state() != self.geom_anim.State.Running and self.settings.get("glow_border", True) and self.settings.get("anim_border", True) and not self.is_strip:
            self._b_angle = (self._b_angle + 4.5) % 360.0; self.update()

    def check_fs(self):
        if self.settings.get("hide_fullscreen", True):
            fs = is_foreground_fullscreen(int(self.winId()))
            if fs and self.isVisible(): self.hide()
            elif not fs and not self.isVisible(): self.show()

    def start_bat_scan(self):
        if getattr(self, "_bb", False): return
        self._bb = True; self._bt = BatteryScannerThread(self); self._bt.scanned.connect(self.on_bats); self._bt.start()
    def on_bats(self, devs):
        self._bb = False
        while self.bat_layout.count():
            w = self.bat_layout.takeAt(0).widget()
            if w: w.deleteLater()
        for ic, pct, nm in devs: self.bat_layout.addWidget(OvalBatteryBadge(ic, pct, nm, self))
        if self.is_expanded and self.settings.get("show_mouse", True): self.bat_container.show()

    def start_media_scan(self):
        if getattr(self, "_mb", False): return
        self._mb = True; self._mt = MediaScannerThread(self); self._mt.media_updated.connect(self.on_media); self._mt.start()
    def on_media(self, info):
        self._mb = False
        if not info: self.media_dot.hide(); self.player_bar.hide(); return
        self.media_dot.setVisible(bool(info.get("playing")))
        t, a = info.get("title", ""), info.get("artist", ""); txt = f"{t} — {a}" if a else t
        self.media_info.setText(txt if len(txt) <= 46 else txt[:44] + "…"); self.btn_mt.setText("⏸" if info.get("playing") else "▶")
        if info.get("thumb"):
            im = QImage.fromData(info["thumb"])
            if not im.isNull(): self.media_cover.setPixmap(QPixmap.fromImage(im).scaled(32, 32, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))
        else: self.media_cover.setPixmap(QPixmap()); self.media_cover.setText("🎵")
        self.player_bar.show()

    def start_dl_scan(self):
        if getattr(self, "_dl_busy", False): return
        self._dl_busy = True
        self._dlt = DownloadScannerThread(self._dl_sizes, self)
        self._dlt.dl_updated.connect(self.on_dl_updated)
        self._dlt.start()

    def on_dl_updated(self, res):
        scr = QApplication.primaryScreen().geometry()
        self._dl_busy = False
        if not res:
            return
        self._dl_sizes = res.get("sizes", {})
        f_info = res.get("file")
        app_nm = res.get("app")
        rx_spd = getattr(self, "_last_rx_spd", 0.0)
        is_downloading = False
        title = ""
        spd_val = 0.0

        if f_info:
            is_downloading = True
            title = f_info["name"]
            spd_val = f_info["speed"] if f_info["speed"] > 1024 else rx_spd
            self._dl_folder = f_info["path"]
        elif app_nm and rx_spd > 1500 * 1024:
            is_downloading = True
            title = app_nm
            spd_val = rx_spd

        if is_downloading:
            self._dl_active = True
            self._dl_done_ticks = 0
            sp_txt = format_speed(spd_val)
            short_t = title if len(title) <= 34 else title[:32] + "…"
            self.dl_bar.setText(f"⬇  {short_t}   •   {sp_txt}")
            self.dl_bar.setStyleSheet("QPushButton { background-color: rgba(56,189,248,24); color: #E0F2FE; border: 1px solid rgba(56,189,248,70); border-radius: 10px; padding: 4px 10px; text-align: left; font-size: 11px; font-weight: 800; }")
            self.dl_bar.show()
            self.dl_pill.setText(f"⬇ {sp_txt}")
            if not self.is_expanded and not self.is_strip:
                self.dl_pill.show()
                g = self.geometry()
                scr = QApplication.primaryScreen().geometry()
                cw = max(self.settings["compact_w"], 215)
                tx = max(8, min(scr.width() - cw - 8, self.anchor_cx - cw // 2))
                if g.width() != cw:
                    self.setGeometry(tx, self.anchor_y, cw, 34)
        else:
            if self._dl_active:
                self._dl_active = False
                self._dl_done_ticks = 2
                self.dl_bar.setText("✅  Загрузка завершена! (Нажми, чтобы открыть папку)")
                self.dl_bar.setStyleSheet("QPushButton { background-color: rgba(34,197,94,30); color: #DCFCE7; border: 1px solid rgba(34,197,94,85); border-radius: 10px; padding: 4px 10px; text-align: left; font-size: 11px; font-weight: 800; }")
                self.dl_bar.show()
                self.dl_pill.setText("✅ Готово")
            elif self._dl_done_ticks > 0:
                self._dl_done_ticks -= 1
            else:
                self.dl_bar.hide()
                if self.dl_pill.isVisible():
                    self.dl_pill.hide()
                    if not self.is_expanded and not self.is_strip:
                        g = self.geometry()
                        scr = QApplication.primaryScreen().geometry()
                        cw = max(self.settings["compact_w"], 215 if getattr(self, "_shutdown_sec", 0) > 0 else (146 if self.settings.get("show_eyes", True) else 100))
                        tx = max(8, min(scr.width() - cw - 8, self.anchor_cx - cw // 2))
                        self.setGeometry(tx, self.anchor_y, cw, 34)

    def open_shutdown_menu(self):
        m = QMenu(self)
        m.setStyleSheet("QMenu { background-color: #18181F; color: #FFFFFF; border: 1px solid #3F3F4E; border-radius: 8px; padding: 4px; } QMenu::item { padding: 6px 14px; border-radius: 5px; } QMenu::item:selected { background-color: #7E22CE; }")
        for mins, lbl in ((15, "⏱ Выключить через 15 мин"), (30, "⏱ Выключить через 30 мин"), (45, "⏱ Выключить через 45 мин"), (60, "⏱ Выключить через 1 час"), (120, "⏱ Выключить через 2 часа")):
            act = m.addAction(lbl)
            act.triggered.connect(lambda checked=False, sec=mins*60: self.set_shutdown_timer(sec))
        m.addSeparator()
        act_cust = m.addAction("⌨️ Ввести минуты вручную...")
        act_cust.triggered.connect(self.ask_custom_shutdown)
        if self._shutdown_sec > 0:
            act_off = m.addAction("❌ Отменить таймер выключения")
            act_off.triggered.connect(lambda: self.set_shutdown_timer(0))
        m.exec(QCursor.pos())

    def ask_custom_shutdown(self):
        self.menu_open = True
        dlg = QDialog(self)
        dlg.setWindowTitle("Таймер выключения ПК")
        dlg.setFixedSize(260, 120)
        dlg.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowCloseButtonHint)
        dlg.setStyleSheet("QDialog { background-color: #16161B; color: #FFFFFF; font-weight: 700; } QLabel { color: #FFFFFF; font-size: 12px; } QSpinBox { background-color: rgba(255,255,255,24); color: #FFFFFF; border: 1px solid rgba(255,255,255,45); border-radius: 7px; padding: 4px 8px; font-size: 13px; font-weight: 800; } QPushButton { background-color: #7E22CE; color: #FFFFFF; border: none; border-radius: 8px; padding: 5px 14px; font-weight: 800; }")
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel("Через сколько минут выключить ПК?"))
        sb = QSpinBox(); sb.setRange(1, 1440); sb.setValue(30); sb.setSuffix(" мин")
        lay.addWidget(sb)
        btn = QPushButton("Запустить таймер")
        btn.clicked.connect(dlg.accept)
        lay.addWidget(btn)
        ok = dlg.exec()
        self.menu_open = False
        if ok:
            self.set_shutdown_timer(sb.value() * 60)
        QTimer.singleShot(300, self.check_mouse_leave)

    def set_shutdown_timer(self, seconds: int):
        self._shutdown_sec = max(0, int(seconds))
        if self._shutdown_sec > 0:
            mm, ss = divmod(self._shutdown_sec, 60)
            hh, mm = divmod(mm, 60)
            self.btn_power.setText(f"⏻ {hh}:{mm:02d}:{ss:02d}" if hh > 0 else f"⏻ {mm:02d}:{ss:02d}")
            self.btn_power.setMinimumWidth(68)
            self.btn_power.setStyleSheet("QPushButton { background: rgba(239,68,68,175); color: #FFFFFF; border: none; border-radius: 7px; padding: 1px 8px; font-size: 11px; font-weight: 800; }")
            self.btn_power.show()
            if not self.is_expanded and not self.is_strip:
                g = self.geometry(); scr = QApplication.primaryScreen().geometry()
                cw = max(self.settings["compact_w"], 215)
                tx = max(8, min(scr.width() - cw - 8, self.anchor_cx - cw // 2))
                self.setGeometry(tx, self.anchor_y, cw, 34)
        else:
            self.btn_power.setMinimumWidth(26)
            self.btn_power.setText("⏻")
            self.btn_power.setStyleSheet("QPushButton { background: rgba(255,255,255,20); color: #E5E7EB; border: none; border-radius: 7px; padding: 1px 7px; font-size: 11px; font-weight: 800; } QPushButton:hover { background: rgba(239,68,68,140); color: #FFFFFF; }")
            if not self.is_expanded:
                self.btn_power.hide()

    def update_stats(self):
        self.clock_label.setText(QTime.currentTime().toString("HH:mm"))
        if getattr(self, "_shutdown_sec", 0) > 0:
            self._shutdown_sec -= 1
            mm, ss = divmod(self._shutdown_sec, 60)
            hh, mm = divmod(mm, 60)
            self.btn_power.setText(f"⏻ {hh}:{mm:02d}:{ss:02d}" if hh > 0 else f"⏻ {mm:02d}:{ss:02d}")
            if self._shutdown_sec <= 0:
                self.btn_power.setText("⏻")
                subprocess.Popen(["shutdown", "/s", "/t", "0"], creationflags=0x08000000)
        if HAS_PSUTIL:
            self.sys_label.setText(f"CPU {int(psutil.cpu_percent(interval=None))}%  RAM {int(psutil.virtual_memory().percent)}%")
            cur_net = psutil.net_io_counters()
            if self._net_prev:
                rx = max(0, cur_net.bytes_recv - self._net_prev.bytes_recv)
                tx = max(0, cur_net.bytes_sent - self._net_prev.bytes_sent)
                self._last_rx_spd = float(rx)
                self.net_label.setText(f"↓ {format_speed(rx)}  ↑ {format_speed(tx)}")
            self._net_prev = cur_net
        if self.is_expanded and not self.menu_open and self.drag_offset is None and not self.geometry().adjusted(-14,-14,14,14).contains(QCursor.pos()):
            self.collapse_island()

    def poll_clipboard(self):
        cb = QApplication.clipboard(); mime = cb.mimeData()
        if mime.hasImage():
            img = cb.image()
            if not img.isNull():
                sig = f"img_{img.width()}x{img.height()}_{img.sizeInBytes()}"
                if sig != self.last_clip_sig: self.last_clip_sig = sig; self.clipboard_history = ([{"type": "image", "image": img}] + self.clipboard_history)[:15]; self.refresh_grid() if self.current_tab == "clip" else None
        elif mime.hasText():
            txt = mime.text().strip()
            if txt and txt != self.last_clip_sig: self.last_clip_sig = txt; self.clipboard_history = ([{"type": "text", "text": txt}] + self.clipboard_history)[:15]; self.refresh_grid() if self.current_tab == "clip" else None

    def take_screenshot(self): self.collapse_island(); self.hide(); QTimer.singleShot(220, lambda: send_win_shortcut(0x10, 0x53)); QTimer.singleShot(3500, self.show)
    def toggle_recording(self): self.collapse_island(); QTimer.singleShot(250, lambda: send_win_shortcut(0x12, 0x52))
    def open_recycle_bin(self): subprocess.Popen(["explorer.exe", "shell:RecycleBinFolder"]); self.collapse_island()
    def open_settings(self):
        self.menu_open = True; dlg = SettingsDialog(self); g = self.geometry(); scr = QApplication.primaryScreen().geometry()
        dx = max(10, min(scr.width() - dlg.width() - 10, g.x() + (g.width() - dlg.width()) // 2)); dy = g.y() + g.height() + 10
        if dy + dlg.height() > scr.height() - 40: dy = max(10, g.y() - dlg.height() - 10)
        dlg.move(dx, dy); dlg.exec(); self.menu_open = False; self.save_config(); QTimer.singleShot(300, self.check_mouse_leave)

    def apply_settings(self):
        self.media_dot.setStyleSheet(f"color: {self.settings['accent_color']}; font-size: 10px; font-weight: 700; background: transparent;")
        self.update()
        g = self.geometry()
        scr = QApplication.primaryScreen().geometry()
        if self.is_expanded:
            self.expanded_container.setFixedWidth(self.settings["expanded_w"] - 28)
            self.setGeometry(g.x(), g.y(), self.settings["expanded_w"], self.settings["expanded_h"])
            self.btn_power.show()
            self.bat_container.setVisible(self.settings["show_mouse"])
            self.net_label.setVisible(self.settings.get("show_net", True))
            self.sys_label.setVisible(self.settings["show_sys"])
        elif not self.is_strip:
            cw = max(self.settings["compact_w"], 215 if getattr(self, "_shutdown_sec", 0) > 0 else (146 if self.settings.get("show_eyes", True) else 100))
            tx = max(8, min(scr.width() - cw - 8, self.anchor_cx - cw // 2))
            self.setGeometry(tx, self.anchor_y, cw, 34)
        self.eyes_widget.setVisible(self.settings.get("show_eyes", True))
        self.eyes_widget.set_emotion_mode(self.settings.get("eye_mode", "normal"))
        self.save_config()

    def expand_island(self):
        self.collapse_timer.stop()
        if self.is_expanded or self.is_strip:
            return
        self.is_expanded = True
        self.eyes_widget.setVisible(self.settings.get("show_eyes", True))
        self.btn_power.show()
        self.bat_container.setVisible(self.settings["show_mouse"])
        self.net_label.setVisible(self.settings.get("show_net", True))
        self.sys_label.setVisible(self.settings["show_sys"])
        self.expanded_container.setFixedWidth(self.settings["expanded_w"] - 28)
        self.expanded_container.show()
        g = self.geometry()
        scr = QApplication.primaryScreen().geometry()
        ew, eh = self.settings["expanded_w"], self.settings["expanded_h"]
        tx = max(8, min(scr.width() - ew - 8, self.anchor_cx - ew // 2))
        self.geom_anim.stop()
        self.geom_anim.setStartValue(g)
        self.geom_anim.setEndValue(QRect(tx, self.anchor_y, ew, eh))
        self.geom_anim.start()
        self.update()

    def collapse_island(self):
        if self.is_strip or self.reordering_idx is not None:
            return
        self.is_expanded = False
        self.expanded_container.hide()
        if getattr(self, "_shutdown_sec", 0) <= 0:
            self.btn_power.hide()
        self.bat_container.hide()
        self.net_label.hide()
        self.sys_label.hide()
        self.eyes_widget.setVisible(self.settings.get("show_eyes", True))
        self.eyes_widget.set_emotion_mode(self.settings.get("eye_mode", "normal"))
        g = self.geometry()
        scr = QApplication.primaryScreen().geometry()
        cw = max(self.settings["compact_w"], 215 if getattr(self, "_shutdown_sec", 0) > 0 else (146 if self.settings.get("show_eyes", True) else 100))
        tx = max(8, min(scr.width() - cw - 8, self.anchor_cx - cw // 2))
        self.geom_anim.stop()
        self.geom_anim.setStartValue(g)
        self.geom_anim.setEndValue(QRect(tx, self.anchor_y, cw, 34))
        self.geom_anim.start()
        self.update()

    def refresh_grid(self):
        while self.grid_layout.count():
            c = self.grid_layout.takeAt(0)
            if c.widget(): c.widget().deleteLater()
        cols = max(3, (self.settings["expanded_w"] - 36) // 90)
        if self.current_tab == "clip":
            if not self.clipboard_history:
                h = QLabel(self.tr("hint_clip")); h.setStyleSheet("color: #E5E7EB; font-size: 12px; font-weight: 700; padding: 35px; background: transparent;"); self.grid_layout.addWidget(h, 0, 0); return
            cc = max(2, (self.settings["expanded_w"] - 36) // 180)
            for i, e in enumerate(self.clipboard_history):
                b = QPushButton(); b.setFixedSize(170, 56); b.setCursor(Qt.CursorShape.PointingHandCursor); b.setStyleSheet("QPushButton { background-color: rgba(255,255,255,20); color: #FFFFFF; border: none; border-radius: 12px; padding: 6px 10px; text-align: left; font-size: 11px; font-weight: 700; }")
                if e["type"] == "text": cl = e["text"].replace("\n", " "); b.setText(f"📝 {cl if len(cl)<=38 else cl[:36]+'…'}"); b.clicked.connect(lambda ch, t=e["text"]: (setattr(self, "last_clip_sig", t), QApplication.clipboard().setText(t), self.collapse_island()))
                else: im = e["image"]; b.setText(f"🖼 {self.tr('clip_img').format(w=im.width(), h=im.height())}"); b.clicked.connect(lambda ch, m=im: (QApplication.clipboard().setImage(m), self.collapse_island()))
                self.grid_layout.addWidget(b, i // cc, i % cc)
            return
        flt = [(idx, e) for idx, e in enumerate(self.items) if self.current_tab == "all" or e.get("category") == self.current_tab]
        if not flt:
            h = QLabel(self.tr("hint_empty")); h.setStyleSheet("color: #E5E7EB; font-size: 12px; font-weight: 700; padding: 35px; background: transparent;"); self.grid_layout.addWidget(h, 0, 0); return
        for pos, (ridx, e) in enumerate(flt): self.grid_layout.addWidget(IslandItemWidget(ridx, e["name"], e["path"], build_safe_pixmap(e["path"], self.icon_provider, 36), self), pos // cols, pos % cols)

    def enterEvent(self, e): self.expand_island() if not self.is_strip else None; super().enterEvent(e)
    def leaveEvent(self, e): self.collapse_timer.start(300) if not self.is_strip else None; super().leaveEvent(e)
    def check_mouse_leave(self): self.collapse_island() if (not self.menu_open and self.drag_offset is None and not self.geometry().contains(QCursor.pos())) else None
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.MiddleButton or (self.is_strip and e.button() == Qt.MouseButton.LeftButton): self.toggle_strip_mode(); return
        if e.button() == Qt.MouseButton.LeftButton and e.position().y() <= 34: self.drag_offset = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(e)
    def mouseMoveEvent(self, e):
        if self.drag_offset is not None and (e.buttons() & Qt.MouseButton.LeftButton):
            np = e.globalPosition().toPoint() - self.drag_offset; self.move(np); self.anchor_cx, self.anchor_y = np.x() + self.width() // 2, np.y(); self.settings["pos_x"], self.settings["pos_y"] = np.x(), np.y()
        super().mouseMoveEvent(e)
    def mouseReleaseEvent(self, e):
        if self.drag_offset is not None: self.drag_offset = None; self.save_config()
        super().mouseReleaseEvent(e)
    def start_reorder(self, idx): self.reordering_idx = idx
    def finish_reorder(self, tidx):
        src, self.reordering_idx = self.reordering_idx, None
        if src is not None and src != tidx and 0 <= src < len(self.items) and 0 <= tidx < len(self.items): self.items.insert(tidx, self.items.pop(src)); self.save_config(); self.refresh_grid()
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls(): e.acceptProposedAction(); self.toggle_strip_mode() if self.is_strip else None; self.expand_island()
    def dropEvent(self, e):
        if any(self.add_item(u.toLocalFile(), save=False) for u in e.mimeData().urls() if u.toLocalFile()): self.save_config(); self.refresh_grid()
    def guess_category(self, path):
        p = Path(path)
        return "folders" if p.is_dir() else ("games" if any(k in p.name.lower() for k in ("minecraft","mcreator","blockbench","modrinth","prism","steam","epic","game","cs2","dota")) else "other")
    def copy_to_vault(self, src_path):
        src = Path(src_path); VAULT_DIR.mkdir(parents=True, exist_ok=True); dest = VAULT_DIR / src.name; c = 1
        while dest.exists() and str(dest).lower() != str(src).lower(): dest = VAULT_DIR / f"{src.stem}_{c}{src.suffix}"; c += 1
        try:
            if str(dest).lower() != str(src).lower(): shutil.copytree(src, dest) if src.is_dir() else shutil.copy2(src, dest)
            return str(dest)
        except Exception: return str(src)
    def add_item(self, path, save=True):
        norm = os.path.normpath(path); name = Path(norm).stem if Path(norm).suffix.lower() in (".lnk",".url",".exe") else Path(norm).name
        if any(i["name"].lower() == name.lower() for i in self.items): return False
        self.items.append({"name": name, "path": self.copy_to_vault(norm), "category": self.guess_category(norm)})
        if save: self.save_config(); self.refresh_grid()
        return True
    def set_item_category(self, path, cat):
        for i in self.items:
            if os.path.normpath(i["path"]).lower() == os.path.normpath(path).lower(): i["category"] = cat
        self.save_config(); self.refresh_grid()
    def remove_item(self, path, ask=True):
        norm = os.path.normpath(path).lower(); tgt = next((i for i in self.items if os.path.normpath(i["path"]).lower() == norm), None)
        if not tgt: return
        if ask:
            self.menu_open = True; box = QMessageBox(self); box.setWindowFlags(box.windowFlags() | Qt.WindowType.WindowStaysOnTopHint); box.setWindowTitle(self.tr("confirm_title")); box.setText(self.tr("confirm_text").format(name=tgt["name"])); box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No); res = box.exec(); self.menu_open = False
            if res != QMessageBox.StandardButton.Yes: return
        self.items = [i for i in self.items if os.path.normpath(i["path"]).lower() != norm]; self.save_config(); self.refresh_grid()
    def add_via_dialog(self):
        self.menu_open = True; files, _ = QFileDialog.getOpenFileNames(self, self.tr("btn_file")); self.menu_open = False
        for f in files: self.add_item(f, save=False)
        if files: self.save_config(); self.refresh_grid()
    def import_desktop(self):
        if any(self.add_item(str(e), save=False) for d in (Path(os.path.expanduser("~"))/"Desktop", Path(os.environ.get("PUBLIC", r"C:\Users\Public"))/"Desktop") if d.exists() for e in d.iterdir() if e.name.lower() != "desktop.ini"): self.save_config(); self.refresh_grid()
    def load_config(self):
        if CONFIG_FILE.exists():
            try:
                data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
                if isinstance(data, list): self.items = data
                elif isinstance(data, dict): self.items = data.get("items", []); self.settings.update(data.get("settings", {}))
            except Exception: self.items = []
    def save_config(self): CONFIG_DIR.mkdir(parents=True, exist_ok=True); CONFIG_FILE.write_text(json.dumps({"settings": self.settings, "items": self.items}, ensure_ascii=False, indent=2), encoding="utf-8")
    def reset_position(self):
        scr = QApplication.primaryScreen().geometry(); has_m = bool(getattr(self, "_marquee_txt", "")) and self.settings.get("pill_media", "cover_title") == "cover_title"
        cw = max(self.settings["compact_w"], 215 if getattr(self, "_shutdown_sec", 0) > 0 else (146 if self.settings.get("show_eyes", True) else 100)); tx = (scr.width() - cw) // 2
        self.anchor_cx, self.anchor_y, self.settings["pos_x"], self.settings["pos_y"] = tx + cw // 2, 6, tx, 6; self.move(tx, 6); self.save_config()
    def setup_tray(self):
        self.tray = QSystemTrayIcon(self); pix = QPixmap(32, 32); pix.fill(Qt.GlobalColor.transparent); p = QPainter(pix); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.setBrush(QColor(25, 16, 30)); p.setPen(QPen(QColor(168, 85, 247), 2)); p.drawRoundedRect(2, 8, 28, 16, 8, 8); p.end()
        self.tray.setIcon(QIcon(pix)); self.tray.setToolTip("WinDynamicIsland"); tm = QMenu()
        self.act_toggle = QAction(self.tr("tray_toggle"), self); self.act_toggle.triggered.connect(lambda: self.setVisible(not self.isVisible()))
        self.act_center = QAction(self.tr("tray_center"), self); self.act_center.triggered.connect(self.reset_position)
        self.act_settings = QAction(self.tr("tray_settings"), self); self.act_settings.triggered.connect(self.open_settings)
        self.act_bin = QAction(self.tr("tray_bin"), self); self.act_bin.triggered.connect(self.open_recycle_bin)
        self.act_auto = QAction(self.tr("tray_autostart"), self); self.act_auto.setCheckable(True); self.act_auto.setChecked(self.is_autostart_enabled()); self.act_auto.triggered.connect(self.toggle_autostart)
        self.act_quit = QAction(self.tr("tray_quit"), self); self.act_quit.triggered.connect(QApplication.instance().quit)
        tm.addActions([self.act_toggle, self.act_center, self.act_settings, self.act_bin]); tm.addSeparator(); tm.addAction(self.act_auto); tm.addSeparator(); tm.addAction(self.act_quit); self.tray.setContextMenu(tm); self.tray.show()
    def is_autostart_enabled(self):
        try: k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ); winreg.QueryValueEx(k, APP_NAME); winreg.CloseKey(k); return True
        except FileNotFoundError: return False
    def toggle_autostart(self, en):
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
        if en: winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, f'"{sys.executable}" "{os.path.abspath(__file__)}"' if not getattr(sys, "frozen", False) else f'"{sys.executable}"')
        else:
            try: winreg.DeleteValue(k, APP_NAME)
            except FileNotFoundError: pass
        winreg.CloseKey(k)

if __name__ == "__main__":
    app = QApplication(sys.argv); app.setQuitOnLastWindowClosed(False); island = DynamicIsland(); island.show(); sys.exit(app.exec())
