import os, glob
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QLabel, QFileDialog
)

class EnzoWallpaperDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.selected_path = ""
        self.setWindowTitle("EnzoOS Wallpaper & Video Gallery")
        self.resize(680, 460)
        self.setStyleSheet("""
            QDialog { background: #140a28; color: #f5f3ff; }
            QListWidget { background: rgba(255,255,255,0.06); border: 1px solid #9333ea; border-radius: 10px; padding: 8px; }
            QListWidget::item { padding: 8px; border-radius: 8px; color: white; }
            QListWidget::item:selected { background: rgba(168, 85, 247, 0.45); border: 1px solid #c084fc; }
            QPushButton { background: #7e22ce; border: none; border-radius: 8px; padding: 9px 14px; color: white; font-weight: bold; }
            QPushButton:hover { background: #9333ea; }
        """)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("<b>Built-in Wallpapers</b> — Click any wallpaper or browse your own image/video:"))

        self.grid = QListWidget()
        self.grid.setViewMode(QListWidget.IconMode)
        self.grid.setIconSize(QSize(160, 100))
        self.grid.setResizeMode(QListWidget.Adjust)
        self.grid.setSpacing(10)
        self.grid.itemDoubleClicked.connect(self.accept_selected)
        lay.addWidget(self.grid, 1)

        for folder in sorted(glob.glob("/usr/share/wallpapers/*")):
            if not os.path.isdir(folder):
                continue
            imgs = [os.path.join(r, f) for r, _, fs in os.walk(folder) for f in fs if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))]
            if imgs:
                best = sorted(imgs)[-1]
                it = QListWidgetItem(QIcon(QPixmap(best).scaled(160, 100, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)), os.path.basename(folder))
                it.setData(Qt.UserRole, best)
                self.grid.addItem(it)

        btns = QHBoxLayout()
        browse_btn = QPushButton("Browse Custom Image / Video...")
        browse_btn.clicked.connect(self.browse_custom)
        apply_btn = QPushButton("Apply Wallpaper")
        apply_btn.clicked.connect(self.accept_selected)
        btns.addWidget(browse_btn)
        btns.addStretch()
        btns.addWidget(apply_btn)
        lay.addLayout(btns)

    def browse_custom(self):
        start_dir = "/mnt/c/Users/Utilisateur/Videos" if os.path.exists("/mnt/c/Users/Utilisateur/Videos") else os.path.expanduser("~")
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose Wallpaper or Video", start_dir,
            "Wallpapers & Videos (*.png *.jpg *.jpeg *.webp *.gif *.mp4 *.webm *.mkv);;All Files (*)",
            options=QFileDialog.Option.DontUseNativeDialog
        )
        if path:
            self.selected_path = path
            self.accept()

    def accept_selected(self):
        cur = self.grid.currentItem()
        if cur:
            self.selected_path = cur.data(Qt.UserRole)
            self.accept()
