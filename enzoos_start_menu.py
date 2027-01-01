import os, glob
from PySide6.QtCore import Qt, QSize, QMimeDatabase
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QLabel
)

class EnzoStartMenu(QFrame):
    def __init__(self, parent, launch_cb, update_cb, logout_cb, reboot_cb, poweroff_cb):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
        self.launch_cb = launch_cb
        self.mime_db = QMimeDatabase()
        self.setFixedSize(440, 520)
        self.setStyleSheet("""
            QFrame { background: rgba(18, 9, 36, 0.95); border: 1px solid #a855f7; border-radius: 14px; color: #f5f3ff; }
            QLineEdit { background: rgba(255,255,255,0.10); border: 1px solid #9333ea; border-radius: 8px; padding: 9px 12px; color: white; font-size: 13px; }
            QListWidget { background: transparent; border: none; font-size: 13px; }
            QListWidget::item { padding: 7px 10px; border-radius: 8px; }
            QListWidget::item:hover, QListWidget::item:selected { background: rgba(168, 85, 247, 0.35); }
            QPushButton { background: rgba(255,255,255,0.09); border: 1px solid rgba(168,85,247,0.45); border-radius: 8px; padding: 7px 9px; color: white; font-weight: bold; }
            QPushButton:hover { background: rgba(168, 85, 247, 0.45); }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(10)

        lay.addWidget(QLabel("<b>EnzoOS 2.1</b> — Search Apps & Files"))

        self.search = QLineEdit()
        self.search.setPlaceholderText("Type to search any app or file...")
        self.search.textChanged.connect(self.refresh_results)
        lay.addWidget(self.search)

        self.results = QListWidget()
        self.results.setIconSize(QSize(26, 26))
        self.results.itemActivated.connect(self.open_item)
        self.results.itemClicked.connect(self.open_item)
        lay.addWidget(self.results, 1)

        pwr = QHBoxLayout()
        for text, ico, cb in [
            ("Update", "system-software-update", update_cb),
            ("Log Out", "system-log-out", logout_cb),
            ("Restart", "system-reboot", reboot_cb),
            ("Power Off", "system-shutdown", poweroff_cb),
        ]:
            b = QPushButton(text)
            b.setIcon(QIcon.fromTheme(ico))
            b.clicked.connect(lambda _, f=cb: (self.hide(), f()))
            pwr.addWidget(b)
        lay.addLayout(pwr)

        self.apps = self.scan_apps()
        self.refresh_results("")

    def scan_apps(self):
        import shutil, re
        items, seen = [], set()
        skip_names = {"kwin", "wayland", "plasma", "xwayland", "avahi", "bssh", "bvnc", "qv4l2", "qvidcap"}
        for path in glob.glob("/usr/share/applications/*.desktop"):
            name, exec_cmd, try_exec, icon = "", "", "", "application-x-executable"
            nodisp, in_entry, is_term = False, False, False
            try:
                for raw in open(path, errors="ignore"):
                    line = raw.strip()
                    if line.startswith("["):
                        if in_entry:
                            break
                        in_entry = (line == "[Desktop Entry]")
                        continue
                    if not in_entry:
                        continue
                    if line in ("NoDisplay=true", "Hidden=true"):
                        nodisp = True
                    elif line == "Terminal=true":
                        is_term = True
                    elif line.startswith("TryExec=") and not try_exec:
                        try_exec = line.split("=", 1)[1].strip()
                    elif line.startswith("Name=") and not name:
                        name = line.split("=", 1)[1].strip()
                    elif line.startswith("Exec=") and not exec_cmd:
                        cmd = line.split("=", 1)[1].strip()
                        cmd = re.sub(r'\s+%[fFuUdDnNickvm]', '', cmd).strip()
                        exec_cmd = cmd
                    elif line.startswith("Icon=") and icon == "application-x-executable":
                        icon = line.split("=", 1)[1].strip()
                if nodisp or not name or not exec_cmd or name in seen:
                    continue
                if any(s in os.path.basename(path).lower() for s in skip_names):
                    continue
                check_bin = try_exec or exec_cmd.split()[0].strip('"')
                if check_bin and not os.path.isabs(check_bin) and not shutil.which(check_bin):
                    # Check common paths when scanning offline/cross-env
                    if not any(os.path.exists(f"{d}/{check_bin}") for d in ("/usr/bin", "/bin", "/usr/local/bin")):
                        continue
                if is_term:
                    exec_cmd = f"konsole -e {exec_cmd}"
                seen.add(name)
                items.append((name, exec_cmd, icon))
            except Exception:
                pass
        return sorted(items, key=lambda x: x[0].lower())

    def file_icon(self, full_path):
        if os.path.isdir(full_path):
            return QIcon.fromTheme("folder")
        mime = self.mime_db.mimeTypeForFile(full_path)
        ico = QIcon.fromTheme(mime.iconName())
        if ico.isNull():
            ico = QIcon.fromTheme(mime.genericIconName(), QIcon.fromTheme("text-x-generic"))
        return ico

    def refresh_results(self, query):
        self.results.clear()
        q = query.strip().lower()
        for name, cmd, icon in self.apps:
            if not q or q in name.lower():
                it = QListWidgetItem(QIcon.fromTheme(icon, QIcon.fromTheme("application-x-executable")), name)
                it.setData(Qt.UserRole, ("app", cmd))
                self.results.addItem(it)
        if q:
            home = os.path.expanduser("~")
            count = 0
            for root, dirs, files in os.walk(home):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for d in dirs:
                    if q in d.lower():
                        full = os.path.join(root, d)
                        it = QListWidgetItem(QIcon.fromTheme("folder"), f"{d}/  ({root.replace(home, '~')})")
                        it.setData(Qt.UserRole, ("file", full))
                        self.results.addItem(it)
                        count += 1
                        if count >= 25:
                            return
                for fn in files:
                    if q in fn.lower():
                        full = os.path.join(root, fn)
                        it = QListWidgetItem(self.file_icon(full), f"{fn}  ({root.replace(home, '~')})")
                        it.setData(Qt.UserRole, ("file", full))
                        self.results.addItem(it)
                        count += 1
                        if count >= 25:
                            return

    def open_item(self, item):
        kind, val = item.data(Qt.UserRole)
        self.hide()
        if kind == "app":
            self.launch_cb(val)
        else:
            self.launch_cb(f'xdg-open "{val}"')
