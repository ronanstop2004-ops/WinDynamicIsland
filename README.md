# WinDynamicIsland — Desktop Shelf & Media Widget for Windows 11

![WinDynamicIsland Preview](preview.png)


**WinDynamicIsland** is a sleek, customizable macOS-style Dynamic Island floating shelf for **Windows 11**, designed to keep your desktop completely clean by storing all your folders, shortcuts, apps, and files inside a smooth translucent pill at the top of your screen.

---

## ✨ Features

- **Clean Desktop Vault (`Drag & Drop`):** Drag and drop any `.exe`, shortcut (`.lnk`), folder, photo, or document onto the island. Everything is safely backed up into the internal vault (`%APPDATA%\WinDynamicIsland\vault\`), so you can delete shortcuts from your Windows Desktop without losing access to them.
- **Built-in Media Player:** Automatically detects active music or video playback on Windows (browsers, Spotify, local players) and displays track info with **Previous / Play-Pause / Next** controls.
- **Category Tabs & Custom Ordering:** Organize items into tabs (`All`, `Games & Mods`, `Folders`) and drag tiles around to rearrange their order.
- **Live Customization (`⚙` Settings):** Adjust collapsed and expanded dimensions, background tint color, accent color, opacity, and toggle system indicators in real time.
- **Free Screen Positioning:** Drag the top bar of the island anywhere on your screen — position saves automatically (with a one-click reset to top-center in the tray menu).
- **System Stats & Wireless Mouse Status:** Live **CPU / RAM** usage and wireless mouse status indicator (`2.4G` / battery).
- **Autostart & System Tray:** Runs quietly in the background with a built-in **Start with Windows** toggle in the system tray.

---

## 🚀 Quick Start (No Python Required)

1. Go to the **[Releases](../../releases)** section on the right.
2. Download **`WinDynamicIsland_v1.exe`**.
3. Run it! Right-click the island icon in the Windows System Tray (near the clock) and enable **Autostart with Windows**.

---

## 🛠️ Run from Source (Python 3.10+)

1. Clone or download this repository:
   ```bash
   git clone https://github.com/YOUR_USERNAME/WinDynamicIsland.git
   cd WinDynamicIsland
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the application:
   ```bash
   python dynamic_island.pyw
   ```

### Build Standalone `.exe`
```bash
pyinstaller --noconsole --onefile --icon="island_icon.ico" --name "WinDynamicIsland" dynamic_island.pyw
```

---

## 🇷🇺 О проекте (Русский)

**WinDynamicIsland** — лёгкий настраиваемый виджет в стиле Dynamic Island для **Windows 11**, позволяющий убрать все ярлыки и папки с рабочего стола внутрь плавно раскрывающейся полупрозрачной пилюли.

### Основные возможности:
- **Встроенное хранилище файлов и папок:** перетащите любые папки, ярлыки, фото или программы в остров — они сохранятся во внутреннее хранилище (`%APPDATA%\WinDynamicIsland\vault\`), после чего рабочий стол можно полностью очистить.
- **Встроенный мини-плеер:** автоматически подхватывает музыку и видео из браузера или плеера с кнопками переключения треков и паузы.
- **Живая кастомизация (`⚙`):** настройка ширины, высоты, цвета фона, прозрачности и отображения индикаторов прямо в реальном времени.
- **Свободное перемещение:** остров можно перетащить за верхнюю панель в любую точку экрана.
- **Запуск без Python:** скачайте готовый **`WinDynamicIsland_v1.exe`** из раздела **[Releases](../../releases)** и включите автозапуск в меню трея.
