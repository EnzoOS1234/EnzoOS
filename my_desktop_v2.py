from enzoos_wall_picker import EnzoWallpaperDialog
import subprocess
from PySide6.QtGui import QIcon
from enzoos_start_menu import EnzoStartMenu
from PySide6.QtCore import QSize
import os
import os, sys, json, subprocess
from datetime import datetime
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QPixmap, QPainter, QMovie
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtMultimediaWidgets import QGraphicsVideoItem
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QPushButton, QLabel, QFrame, QMenu, QFileDialog, QTextEdit,
    QGraphicsView, QGraphicsScene, QProgressBar, QSlider
)

DISTRO_NAME = "EnzoOS"
CFG_PATH = os.path.expanduser("~/.enzoos_config.json")

def get_ram_usage():
    try:
        mem = {l.split(":")[0].strip(): int(l.split(":")[1].strip().split()[0]) for l in open("/proc/meminfo")}
        tot, avail = mem["MemTotal"] / 1024, mem["MemAvailable"] / 1024
        used = tot - avail
        return f"{used:.0f} MB / {tot:.0f} MB ({used/tot*100:.0f}%)"
    except Exception:
        return "N/A"

class WallpaperCanvas(QWidget):
    def __init__(self):
        super().__init__()
        self.bg_pixmap, self.bg_movie, self.is_muted = None, None, True
        self.setObjectName("Canvas")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet("QWidget#Canvas { background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #0f0722, stop:0.5 #231152, stop:1 #091d3e); }")

        self.scene = QGraphicsScene(self)
        self.view = QGraphicsView(self.scene, self)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.view.setFrameShape(QFrame.NoFrame)
        self.view.setStyleSheet("background: transparent;")
        self.view.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.view.hide()

        self.video_item = QGraphicsVideoItem()
        self.video_item.setAspectRatioMode(Qt.KeepAspectRatioByExpanding)
        self.scene.addItem(self.video_item)

        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.audio.setMuted(True)
        self.player.setAudioOutput(self.audio)
        self.player.setVideoOutput(self.video_item)
        self.player.setLoops(QMediaPlayer.Infinite)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.view.setGeometry(0, 0, self.width(), self.height())
        self.scene.setSceneRect(0, 0, self.width(), self.height())
        self.video_item.setSize(self.size())

    def _stop_media(self):
        if self.bg_movie:
            self.bg_movie.stop()
            self.bg_movie = None
        self.player.stop()
        self.view.hide()

    def set_wallpaper(self, path):
        self._stop_media()
        self.bg_pixmap = None
        low = path.lower()
        if low.endswith((".mp4", ".webm", ".mkv", ".mov", ".avi")):
            self.view.setGeometry(0, 0, self.width(), self.height())
            self.scene.setSceneRect(0, 0, self.width(), self.height())
            self.video_item.setSize(self.size())
            self.view.show()
            self.view.lower()
            self.audio.setMuted(self.is_muted)
            self.player.setSource(QUrl.fromLocalFile(path))
            self.player.play()
            return
        if low.endswith(".gif"):
            m = QMovie(path)
            if m.isValid():
                self.bg_movie = m
                self.bg_movie.frameChanged.connect(self.update)
                self.bg_movie.start()
                self.update()
                return
        pm = QPixmap(path)
        if not pm.isNull():
            self.bg_pixmap = pm
            self.update()

    def clear_wallpaper(self, css):
        self._stop_media()
        self.bg_pixmap = None
        self.setStyleSheet(css)
        self.update()

    def paintEvent(self, e):
        super().paintEvent(e)
        frame = self.bg_movie.currentPixmap() if self.bg_movie else self.bg_pixmap
        if frame and not frame.isNull():
            p = QPainter(self)
            s = frame.scaled(self.size(), Qt.KeepAspectRatioByExpanding, Qt.FastTransformation)
            p.drawPixmap((self.width() - s.width()) // 2, (self.height() - s.height()) // 2, s)

class EnzoDesktopV2(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{DISTRO_NAME} 2.0 • Custom Desktop Environment")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnBottomHint | Qt.WindowDoesNotAcceptFocus)
        self.setGeometry(QApplication.primaryScreen().geometry())
        self.setStyleSheet("""
            QPushButton#DesktopIcon { background: rgba(15, 10, 30, 0.58); color: #f8f5ff; border: 1px solid rgba(255,255,255,0.18); border-radius: 16px; padding: 10px; font-size: 13px; font-weight: bold; }
            QPushButton#DesktopIcon:hover { background: rgba(168, 85, 247, 0.42); border: 1px solid #d8b4fe; }
            QFrame#GlassCard { background: rgba(14, 10, 28, 0.68); border: 1px solid rgba(192,132,252,0.32); border-radius: 16px; }
            QFrame#Taskbar { background: rgba(11, 8, 22, 0.92); border-top: 1px solid rgba(192,132,252,0.4); }
            QPushButton#StartBtn { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #9333ea, stop:1 #ec4899); color: white; border: none; border-radius: 10px; padding: 7px 18px; font-weight: bold; font-size: 14px; }
            QPushButton#BarBtn { background: rgba(255,255,255,0.08); color: #f3e8ff; border: 1px solid rgba(255,255,255,0.14); border-radius: 8px; padding: 6px 12px; font-size: 12px; font-weight: bold; }
            QPushButton#BarBtn:hover { background: rgba(168, 85, 247, 0.35); }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.canvas = WallpaperCanvas()
        c_layout = QHBoxLayout(self.canvas)
        c_layout.setContentsMargins(28, 28, 28, 28)

        left_col = QVBoxLayout()
        grid = QGridLayout()
        grid.setSpacing(16)
        apps = [
            ("Files\n(Dolphin)", "dolphin"),
            ("System\nSettings", "systemsettings"),
            ("Terminal\n(Konsole)", "konsole"),
            ("Code Editor\n(Kate)", "kate"),
            ("Firefox\nBrowser", "firefox"),
            ("Install\nEnzoOS", "konsole -e enzoos-install"),
        ]
        for idx, (label, cmd) in enumerate(apps):
            btn = QPushButton(label)
            ico_names = {
                "Files\n(Dolphin)": "system-file-manager",
                "System\nSettings": "preferences-system",
                "Terminal\n(Konsole)": "utilities-terminal",
                "Code Editor\n(Kate)": "accessories-text-editor",
                "Firefox\nBrowser": "firefox",
                "Install\nEnzoOS": "drive-harddisk",
            }
            if label in ico_names:
                btn.setIcon(QIcon.fromTheme(ico_names[label]))
                btn.setIconSize(QSize(42, 42))
            btn.setObjectName("DesktopIcon")
            btn.setFixedSize(115, 105)
            btn.clicked.connect(lambda checked=False, c=cmd: self.launch_app(c))
            grid.addWidget(btn, idx // 2, idx % 2)
        left_col.addLayout(grid)
        left_col.addStretch()
        c_layout.addLayout(left_col)
        c_layout.addStretch()

        right_col = QVBoxLayout()
        right_col.setSpacing(16)
        sys_card = QFrame()
        sys_card.setObjectName("GlassCard")
        sys_card.setFixedWidth(310)
        sc = QVBoxLayout(sys_card)
        sc.setContentsMargins(16, 14, 16, 14)
        t = QLabel(f"🐾 {DISTRO_NAME} System Monitor")
        t.setStyleSheet("color: #e9d5ff; font-size: 15px; font-weight: bold;")
        sc.addWidget(t)
        k_lbl = QLabel(f"Kernel: {os.uname().release}")
        k_lbl.setStyleSheet("color: #c4b5fd; font-size: 12px;")
        sc.addWidget(k_lbl)
        self.ram_lbl = QLabel(f"RAM: {get_ram_usage()}")
        self.ram_lbl.setStyleSheet("color: #f0abfc; font-size: 12px; font-weight: bold;")
        sc.addWidget(self.ram_lbl)

        note_card = QFrame()
        note_card.setObjectName("GlassCard")
        note_card.setFixedSize(310, 230)
        nc = QVBoxLayout(note_card)
        nc.setContentsMargins(14, 12, 14, 12)
        nt = QLabel("📌 EnzoOS Scratchpad")
        nt.setStyleSheet("color: #e9d5ff; font-size: 13px; font-weight: bold;")
        nc.addWidget(nt)
        self.notes = QTextEdit()
        notes = self.notes
        notes.setPlaceholderText("Write ideas for your distro here...")
        notes.setStyleSheet("QTextEdit { background: rgba(0,0,0,0.35); color: #f5f3ff; border: 1px solid rgba(255,255,255,0.12); border-radius: 10px; padding: 8px; font-size: 12px; }")
        nc.addWidget(notes)

        right_col.addWidget(sys_card)
        right_col.addWidget(note_card)
        right_col.addStretch()
        c_layout.addLayout(right_col)

        taskbar = QFrame()
        taskbar.setObjectName("Taskbar")
        taskbar.setFixedHeight(52)
        tb = QHBoxLayout(taskbar)
        tb.setContentsMargins(12, 6, 12, 6)

        self.start_btn = QPushButton(f"◈ {DISTRO_NAME}")
        self.start_btn.setObjectName("StartBtn")
        def open_win_menu():
            if not hasattr(self, "win_menu"):
                self.win_menu = EnzoStartMenu(
                    self,
                    self.launch_app,
                    lambda: self.launch_app("konsole -e bash -c 'enzoos-update; read -p \"Press Enter...\"'"),
                    lambda: os.system("openbox --exit 2>/dev/null || pkill -KILL -u $USER"),
                    lambda: os.system("systemctl reboot"),
                    lambda: (os.system("systemctl poweroff 2>/dev/null || true"), QApplication.quit())
                )
            pos = self.start_btn.mapToGlobal(self.start_btn.rect().topLeft())
            self.win_menu.move(pos.x(), pos.y() - self.win_menu.height() - 8)
            self.win_menu.show()
            self.win_menu.search.setFocus()
        self.start_btn.clicked.connect(open_win_menu)

        wp_btn = QPushButton("▣ Set Wallpaper")
        wp_btn.setObjectName("BarBtn")
        wp_btn.clicked.connect(self.pick_wallpaper)

        theme_btn = QPushButton("◐ Cycle Theme")
        theme_btn.setObjectName("BarBtn")
        theme_btn.clicked.connect(self.cycle_theme)

        self.is_muted = True
        self.mute_btn = QPushButton("♪ Muted")
        self.mute_btn.setObjectName("BarBtn")
        self.mute_btn.clicked.connect(self.toggle_mute)

        self.themes = [
            "QWidget#Canvas { background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #0f0722, stop:0.5 #231152, stop:1 #091d3e); }",
            "QWidget#Canvas { background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #1f091d, stop:0.5 #4a154b, stop:1 #1b1035); }",
            "QWidget#Canvas { background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #041c2c, stop:0.5 #0d3b66, stop:1 #1d2d44); }",
        ]
        self.theme_idx = 0
        self.status_lbl = QLabel("Ready")
        self.status_lbl.setStyleSheet("color: #c084fc; font-size: 12px; padding: 0 8px;")
        self.clock_lbl = QLabel()
        self.clock_lbl.setStyleSheet("color: #f3e8ff; font-size: 13px; font-weight: bold; padding: 0 10px;")

        self.win_bar_widget = QWidget()
        self.win_bar_layout = QHBoxLayout(self.win_bar_widget)
        self.win_bar_layout.setContentsMargins(6, 0, 6, 0)
        self.win_bar_layout.setSpacing(6)
        self._win_ids_cache = []

        self.net_btn = QPushButton("🌐 Checking...")
        self.net_btn.setObjectName("BarBtn")
        self.net_btn.clicked.connect(self.open_network)

        self.vol_btn = QPushButton("🔊 100%")
        self.vol_btn.setObjectName("BarBtn")
        self.vol_btn.clicked.connect(self.toggle_vol_popup)

        self.vol_popup = QFrame(self)
        self.vol_popup.setStyleSheet("QFrame { background: rgba(18, 12, 36, 0.96); border: 1px solid #a855f7; border-radius: 12px; }")
        self.vol_popup.setFixedSize(210, 64)
        vp_lay = QHBoxLayout(self.vol_popup)
        vp_lay.setContentsMargins(12, 8, 12, 8)
        self.vol_mute_icon = QPushButton("🔊")
        self.vol_mute_icon.setStyleSheet("background: transparent; color: white; font-size: 16px; border: none;")
        self.vol_mute_icon.clicked.connect(self.toggle_sys_mute)
        self.vol_slider = QSlider(Qt.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(100)
        self.vol_slider.setStyleSheet("""
            QSlider::groove:horizontal { height: 6px; background: rgba(255,255,255,0.2); border-radius: 3px; }
            QSlider::handle:horizontal { background: #ec4899; width: 14px; margin: -4px 0; border-radius: 7px; }
            QSlider::sub-page:horizontal { background: #9333ea; border-radius: 3px; }
        """)
        self.vol_slider.valueChanged.connect(self.set_sys_volume)
        vp_lay.addWidget(self.vol_mute_icon)
        vp_lay.addWidget(self.vol_slider)
        self.vol_popup.hide()

        tb.addWidget(self.start_btn)
        tb.addWidget(wp_btn)
        tb.addWidget(theme_btn)
        tb.addWidget(self.mute_btn)
        tb.addWidget(self.win_bar_widget, 1)
        tb.addWidget(self.status_lbl)
        tb.addWidget(self.net_btn)
        tb.addWidget(self.vol_btn)
        tb.addWidget(self.clock_lbl)

        root.addWidget(self.canvas, 1)
        root.addWidget(taskbar)
        self.notes.textChanged.connect(self.save_cfg)
        self.setup_splash()
        timer = QTimer(self)
        timer.timeout.connect(self.tick)
        timer.start(1000)
        self.tick()

    def setup_splash(self):
        self.splash = QFrame(self)
        self.splash.setStyleSheet("background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #0b051a, stop:0.5 #1b0d3d, stop:1 #071329);")
        self.splash.setGeometry(0, 0, self.width(), self.height())
        sl = QVBoxLayout(self.splash)
        sl.setAlignment(Qt.AlignCenter)
        sl.setSpacing(16)

        logo = QLabel(f"🐾  {DISTRO_NAME}")
        logo.setAlignment(Qt.AlignCenter)
        logo.setStyleSheet("color: #f5f3ff; font-size: 46px; font-weight: bold; background: transparent;")

        self.boot_msg = QLabel("Initializing EnzoOS Kernel...")
        self.boot_msg.setAlignment(Qt.AlignCenter)
        self.boot_msg.setStyleSheet("color: #c084fc; font-size: 15px; background: transparent;")

        self.boot_bar = QProgressBar()
        self.boot_bar.setFixedSize(360, 14)
        self.boot_bar.setRange(0, 100)
        self.boot_bar.setValue(0)
        self.boot_bar.setTextVisible(False)
        self.boot_bar.setStyleSheet("QProgressBar { background: rgba(255,255,255,0.1); border-radius: 7px; } QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #9333ea, stop:1 #ec4899); border-radius: 7px; }")

        sl.addWidget(logo)
        sl.addWidget(self.boot_msg)
        sl.addWidget(self.boot_bar, alignment=Qt.AlignCenter)
        self.splash.raise_()
        self.splash.show()

        self.boot_step = 0
        self.boot_timer = QTimer(self)
        self.boot_timer.timeout.connect(self._tick_boot)
        self.boot_timer.start(35)

    def _tick_boot(self):
        self.boot_step += 4
        self.boot_bar.setValue(min(100, self.boot_step))
        if self.boot_step == 20:
            self.boot_msg.setText(f"Loading Kernel {os.uname().release}...")
        elif self.boot_step == 52:
            self.boot_msg.setText("Mounting user workspace...")
        elif self.boot_step == 80:
            self.boot_msg.setText("Starting EnzoOS Desktop Shell...")
        if self.boot_step >= 100:
            self.boot_timer.stop()
            self.splash.hide()
            QTimer.singleShot(50, self.load_cfg)

    def start_shutdown(self):
        self.canvas._stop_media()
        self.splash.setGeometry(0, 0, self.width(), self.height())
        self.boot_msg.setText(f"Shutting down {DISTRO_NAME}...")
        self.boot_bar.setValue(100)
        self.splash.raise_()
        self.splash.show()
        self.shut_step = 100
        self.shut_timer = QTimer(self)
        self.shut_timer.timeout.connect(self._tick_shutdown)
        self.shut_timer.start(30)

    def _tick_shutdown(self):
        self.shut_step -= 5
        self.boot_bar.setValue(max(0, self.shut_step))
        if self.shut_step == 50:
            self.boot_msg.setText("Saving session & stopping services...")
            if self.shut_step <= 0:
                self.shut_timer.stop()
                os.system("systemctl poweroff 2>/dev/null || true")
                QApplication.quit()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "splash") and self.splash.isVisible():
            self.splash.setGeometry(0, 0, self.width(), self.height())

    def save_cfg(self):
        data = {
            "wallpaper": getattr(self, "current_wp", ""),
            "theme_idx": self.theme_idx,
            "is_muted": self.is_muted,
            "notes": self.notes.toPlainText(),
        }
        try:
            with open(CFG_PATH, "w") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    def load_cfg(self):
        if not os.path.exists(CFG_PATH):
            return
        try:
            with open(CFG_PATH) as f:
                data = json.load(f)
            self.is_muted = data.get("is_muted", True)
            self.canvas.is_muted = self.is_muted
            self.canvas.audio.setMuted(self.is_muted)
            self.mute_btn.setText("♪ Muted" if self.is_muted else "♫ Sound On")
            self.theme_idx = data.get("theme_idx", 0) % len(self.themes)
            self.canvas.clear_wallpaper(self.themes[self.theme_idx])
            wp = data.get("wallpaper", "")
            if wp and os.path.exists(wp):
                self.current_wp = wp
                self.canvas.set_wallpaper(wp)
                self.status_lbl.setText(f"Restored: {os.path.basename(wp)}")
            if "notes" in data:
                self.notes.blockSignals(True)
                self.notes.setPlainText(data["notes"])
                self.notes.blockSignals(False)
        except Exception:
            pass

    def check_kde_wallpaper(self):
        cfg = os.path.expanduser("~/.config/plasma-org.kde.plasma.desktop-appletsrc")
        if not os.path.exists(cfg):
            return
        vals = [l.strip().split("=", 1)[1].replace("file://", "").rstrip("/") for l in open(cfg, errors="ignore") if l.strip().startswith("Image=")]
        if not vals:
            return
        prev = getattr(self, "_kde_wp_list", None)
        if prev is None:
            self._kde_wp_list = list(vals)
            return
        if vals == prev:
            return
        changed = [v for v in vals if v not in prev]
        self._kde_wp_list = list(vals)
        val = changed[-1] if changed else vals[-1]
        if os.path.isdir(val):
            imgs = [os.path.join(r, f) for r, _, fs in os.walk(val) for f in fs if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))]
            if imgs:
                val = sorted(imgs)[-1]
        if os.path.isfile(val) and val != getattr(self, "current_wp", ""):
            self.current_wp = val
            self.canvas.set_wallpaper(val)
            self.status_lbl.setText(f"Wallpaper: {os.path.basename(val)}")
            self.save_cfg()

    def showEvent(self, e):
        super().showEvent(e)
        try:
            wid = int(self.winId())
            subprocess.Popen(["xprop", "-id", str(wid), "-f", "_NET_WM_STATE", "32a", "-set", "_NET_WM_STATE", "_NET_WM_STATE_BELOW,_NET_WM_STATE_SKIP_TASKBAR,_NET_WM_STATE_SKIP_PAGER"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    def refresh_window_list(self):
        try:
            out = subprocess.check_output(["xprop", "-root", "_NET_CLIENT_LIST"], stderr=subprocess.DEVNULL, text=True)
            if "#" not in out:
                return
            wids = [w.strip() for w in out.split("#", 1)[1].split(",") if w.strip().startswith("0x")]
            my_hex = hex(int(self.winId()))
            wins = []
            for w in wids:
                if int(w, 16) == int(my_hex, 16):
                    continue
                wtype = subprocess.check_output(["xprop", "-id", w, "_NET_WM_WINDOW_TYPE"], stderr=subprocess.DEVNULL, text=True)
                if "DESKTOP" in wtype or "DOCK" in wtype:
                    continue
                name_out = subprocess.check_output(["xprop", "-id", w, "_NET_WM_NAME"], stderr=subprocess.DEVNULL, text=True)
                title = name_out.split("=", 1)[1].strip().strip('"') if "=" in name_out else "App"
                if "EnzoOS" in title and "Custom Desktop" in title:
                    continue
                wins.append((w, title[:18] + ("…" if len(title) > 18 else "")))
            if wins == self._win_ids_cache:
                return
            self._win_ids_cache = wins
            while self.win_bar_layout.count():
                item = self.win_bar_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            for w, title in wins[:6]:
                btn = QPushButton(f"🗔 {title}")
                btn.setObjectName("BarBtn")
                btn.clicked.connect(lambda _, wid=w: self.focus_window(wid))
                self.win_bar_layout.addWidget(btn)
            self.win_bar_layout.addStretch()
        except Exception:
            pass

    def focus_window(self, wid):
        subprocess.Popen(["wmctrl", "-i", "-a", wid], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.Popen(["xdotool", "windowmap", wid, "windowactivate", wid], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def update_network_status(self):
        try:
            out = subprocess.check_output(["nmcli", "-t", "-f", "TYPE,STATE,CONNECTION", "dev"], stderr=subprocess.DEVNULL, text=True)
            eth, wifi = None, None
            for line in out.splitlines():
                parts = line.split(":")
                if len(parts) >= 3 and parts[1] == "connected":
                    if parts[0] == "ethernet":
                        eth = parts[2] or "Ethernet"
                    elif parts[0] == "wifi":
                        wifi = parts[2] or "Wi-Fi"
            if wifi:
                self.net_btn.setText(f"📶 {wifi[:14]}")
            elif eth:
                self.net_btn.setText("🌐 Wired")
            else:
                self.net_btn.setText("⚠️ Offline")
        except Exception:
            self.net_btn.setText("🌐 Net")

    def open_network(self):
        self.launch_app("nm-connection-editor || konsole -e nmtui")

    def sync_audio_status(self):
        try:
            vol_out = subprocess.check_output(["pactl", "get-sink-volume", "@DEFAULT_SINK@"], stderr=subprocess.DEVNULL, text=True)
            mute_out = subprocess.check_output(["pactl", "get-sink-mute", "@DEFAULT_SINK@"], stderr=subprocess.DEVNULL, text=True)
            muted = "yes" in mute_out.lower()
            pct = 100
            for tok in vol_out.split():
                if tok.endswith("%"):
                    pct = min(100, int(tok[:-1]))
                    break
            self.vol_btn.setText("🔇 Muted" if muted or pct == 0 else f"🔊 {pct}%")
            self.vol_mute_icon.setText("🔇" if muted else "🔊")
            if not self.vol_slider.isSliderDown():
                self.vol_slider.blockSignals(True)
                self.vol_slider.setValue(pct)
                self.vol_slider.blockSignals(False)
        except Exception:
            pass

    def toggle_vol_popup(self):
        if self.vol_popup.isVisible():
            self.vol_popup.hide()
        else:
            pos = self.vol_btn.mapToGlobal(self.vol_btn.rect().topLeft())
            self.vol_popup.move(max(10, pos.x() - 90), pos.y() - self.vol_popup.height() - 8)
            self.vol_popup.show()
            self.vol_popup.raise_()

    def set_sys_volume(self, val):
        subprocess.Popen(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "0"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.Popen(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{val}%"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.vol_btn.setText(f"🔊 {val}%")

    def toggle_sys_mute(self):
        subprocess.Popen(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        QTimer.singleShot(100, self.sync_audio_status)

    def tick(self):
        self.check_kde_wallpaper()
        self.refresh_window_list()
        self.update_network_status()
        self.sync_audio_status()
        self.clock_lbl.setText(datetime.now().strftime("%H:%M:%S  •  %d/%m/%Y"))
        self.ram_lbl.setText(f"RAM: {get_ram_usage()}")

    def toggle_mute(self):
        self.is_muted = not self.is_muted
        self.canvas.is_muted = self.is_muted
        self.canvas.audio.setMuted(self.is_muted)
        self.mute_btn.setText("♪ Muted" if self.is_muted else "♫ Sound On")
        self.status_lbl.setText("Audio Muted" if self.is_muted else "Audio Unmuted")
        self.save_cfg()

    def pick_wallpaper(self):
        dlg = EnzoWallpaperDialog(self)
        if dlg.exec() and dlg.selected_path:
            path = dlg.selected_path
            if path.lower().endswith((".mp4", ".webm", ".mkv", ".mov")):
                opt = os.path.expanduser("~/.enzoos_wall_1080p.mp4")
                if path != opt:
                    self.status_lbl.setText("Optimizing video to 1080p 30fps...")
                    QApplication.processEvents()
                    subprocess.run(["ffmpeg", "-y", "-i", path, "-vf", "scale=1920:-2,fps=30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "128k", opt], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    if os.path.exists(opt):
                        path = opt
            self.current_wp = path
            self.canvas.set_wallpaper(path)
            self.status_lbl.setText(f"Saved: {os.path.basename(path)}")
            self.save_cfg()

    def cycle_theme(self):
        self.current_wp = ""
        self.theme_idx = (self.theme_idx + 1) % len(self.themes)
        self.canvas.clear_wallpaper(self.themes[self.theme_idx])
        self.status_lbl.setText(f"Theme #{self.theme_idx + 1}")
        self.save_cfg()

    def launch_app(self, cmd):
        self.status_lbl.setText(f"Launched: {cmd}")
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "xcb"
        env["MOZ_ENABLE_WAYLAND"] = "0"
        env["XDG_CURRENT_DESKTOP"] = "KDE"
        env["QT_ICON_THEME"] = "breeze-dark"
        if "DBUS_SESSION_BUS_ADDRESS" not in env:
            try:
                out = subprocess.check_output(["dbus-launch", "--sh-syntax"], text=True)
                for l in out.splitlines():
                    if "=" in l and l.startswith("DBUS_SESSION_BUS_ADDRESS"):
                        k, v = l.split("=", 1)
                        val = v.rstrip(";").strip("'\"")
                        os.environ[k] = env[k] = val
            except Exception:
                pass
        subprocess.Popen(cmd, shell=True, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

app = QApplication(sys.argv)
win = EnzoDesktopV2()
win.show()
sys.exit(app.exec())
