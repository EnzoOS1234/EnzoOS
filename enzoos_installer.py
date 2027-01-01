import os, sys, subprocess
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QStackedWidget,
    QComboBox, QLineEdit, QPushButton, QProgressBar, QTextEdit, QMessageBox, QRadioButton
)

KEYMAPS = [
    ("France - AZERTY (fr)", "fr"),
    ("United States - QWERTY (us)", "us"),
    ("United Kingdom - QWERTY (uk)", "uk"),
    ("Germany - QWERTZ (de)", "de"),
    ("Spain - QWERTY (es)", "es"),
    ("Italy - QWERTY (it)", "it"),
    ("Belgium - AZERTY (be)", "be-latin1"),
    ("Switzerland - QWERTZ (ch)", "sg"),
    ("Canada - Multilingual (ca)", "cf"),
    ("Portugal - QWERTY (pt)", "pt-latin1"),
    ("Netherlands - QWERTY (nl)", "nl"),
    ("Sweden - QWERTY (se)", "sv-latin1"),
    ("Norway - QWERTY (no)", "no"),
    ("Denmark - QWERTY (dk)", "dk"),
    ("Finland - QWERTY (fi)", "fi"),
    ("Poland - QWERTY (pl)", "pl"),
    ("Russia - Cyrillic (ru)", "ru"),
    ("Japan - JIS (jp)", "jp106"),
    ("Brazil - ABNT2 (br)", "br-abnt2"),
    ("Latin America - QWERTY (latam)", "la-latin1"),
]

class InstallWorker(QThread):
    log_sig = Signal(str)
    prog_sig = Signal(int)
    done_sig = Signal(bool, str)

    def __init__(self, mode, disk, root_part, efi_part, keymap, tz, user, passwd, hostname):
        super().__init__()
        self.mode, self.disk = mode, disk
        self.root_part, self.efi_part = root_part, efi_part
        self.keymap, self.tz = keymap, tz
        self.user, self.passwd, self.hostname = user, passwd, hostname

    def run_cmd(self, cmd):
        self.log_sig.emit(f"$ {cmd}")
        p = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in p.stdout:
            self.log_sig.emit(line.rstrip())
        p.wait()
        return p.returncode

    def run(self):
        try:
            is_uefi = os.path.exists("/sys/firmware/efi")
            if self.mode == "auto":
                d = self.disk
                pfx = f"{d}p" if ("nvme" in d or "mmcblk" in d) else d
                self.prog_sig.emit(10)
                if is_uefi:
                    efi_p, root_p = f"{pfx}1", f"{pfx}2"
                    self.log_sig.emit(f"Partitioning {d} (UEFI: 512M EFI + Root)...")
                    if self.run_cmd(f"parted -s {d} mklabel gpt mkpart ESP fat32 1MiB 513MiB set 1 esp on mkpart primary ext4 513MiB 100%") != 0:
                        self.done_sig.emit(False, "Failed to partition disk.")
                        return
                    self.prog_sig.emit(25)
                    self.run_cmd(f"mkfs.fat -F32 {efi_p} && mkfs.ext4 -F {root_p}")
                else:
                    efi_p, root_p = None, f"{pfx}1"
                    self.log_sig.emit(f"Partitioning {d} (Legacy BIOS: MBR Root)...")
                    if self.run_cmd(f"parted -s {d} mklabel msdos mkpart primary ext4 1MiB 100% set 1 boot on") != 0:
                        self.done_sig.emit(False, "Failed to partition disk.")
                        return
                    self.prog_sig.emit(25)
                    self.run_cmd(f"mkfs.ext4 -F {root_p}")
            else:
                efi_p, root_p = (self.efi_part if is_uefi else None), self.root_part
                self.prog_sig.emit(25)
                self.run_cmd(f"mkfs.ext4 -F {root_p}")

            self.prog_sig.emit(35)
            if is_uefi and efi_p:
                self.run_cmd(f"mount {root_p} /mnt && mkdir -p /mnt/boot && mount {efi_p} /mnt/boot")
            else:
                self.run_cmd(f"mount {root_p} /mnt && mkdir -p /mnt/boot")

            self.prog_sig.emit(50)
            self.log_sig.emit("Copying EnzoOS system to disk...")
            self.run_cmd("rsync -aAX --exclude={'/dev/*','/proc/*','/sys/*','/tmp/*','/run/*','/mnt/*','/media/*','/lost+found'} / /mnt/")

            self.prog_sig.emit(75)
            self.run_cmd("genfstab -U /mnt > /mnt/etc/fstab")
            self.run_cmd(f"echo '{self.hostname}' > /mnt/etc/hostname")
            self.run_cmd(f"echo 'KEYMAP={self.keymap}' > /mnt/etc/vconsole.conf")
            self.run_cmd(f"ln -sf /usr/share/zoneinfo/{self.tz} /mnt/etc/localtime")
            self.run_cmd("touch /mnt/etc/enzoos-installed")
            self.run_cmd("rm -f /mnt/root/enzoos_installer.py /mnt/root/.zlogin")

            self.run_cmd(f"arch-chroot /mnt useradd -m -G wheel,audio,video -s /bin/bash {self.user}")
            self.run_cmd(f"echo '{self.user}:{self.passwd}' | arch-chroot /mnt chpasswd")
            self.run_cmd("sed -i 's/^# %wheel ALL=(ALL:ALL) ALL/%wheel ALL=(ALL:ALL) ALL/' /mnt/etc/sudoers")
            self.run_cmd(f"cp /root/my_desktop_v2.py /root/enzoos_start_menu.py /root/enzoos_wall_picker.py /mnt/home/{self.user}/")
            self.run_cmd(f"if [ -f /mnt/etc/systemd/system/getty@tty1.service.d/autologin.conf ]; then sed -i 's/--autologin root/--autologin {self.user}/g' /mnt/etc/systemd/system/getty@tty1.service.d/autologin.conf; fi")

            xkb = "gb" if self.keymap == "uk" else self.keymap.split("-")[0]
            self.run_cmd(f"printf '#!/bin/sh\\nxrandr --auto 2>/dev/null\\nsetxkbmap {xkb} &\\nxsetroot -cursor_name left_ptr &\\npicom -b &\nopenbox &\\nexec dbus-run-session -- sh -c \"pipewire & sleep 0.5; pipewire-pulse & wireplumber & sleep 0.5; exec env QT_QPA_PLATFORM=xcb XDG_CURRENT_DESKTOP=KDE QT_ICON_THEME=breeze-dark python3 /home/{self.user}/my_desktop_v2.py\"\\n' > /mnt/home/{self.user}/.xinitrc")
            self.run_cmd(f"chmod +x /mnt/home/{self.user}/.xinitrc")
            self.run_cmd(f"printf '[[ -z $DISPLAY && $XDG_VTNR -eq 1 ]] && startx\\n' > /mnt/home/{self.user}/.bash_profile")
            self.run_cmd(f"arch-chroot /mnt chown -R {self.user}:{self.user} /home/{self.user}")

            self.prog_sig.emit(88)
            self.run_cmd("cp /run/archiso/bootmnt/arch/boot/*/vml* /mnt/boot/vmlinuz-linux")
            self.run_cmd("rm -rf /mnt/etc/mkinitcpio.conf.d/*")
            self.run_cmd("printf 'MODULES=()\\nHOOKS=(base udev autodetect microcode modconf kms keyboard keymap consolefont block filesystems fsck)\\n' > /mnt/etc/mkinitcpio.conf")
            self.run_cmd('sed -i \'s/^GRUB_DISTRIBUTOR=.*/GRUB_DISTRIBUTOR="EnzoOS"/\' /mnt/etc/default/grub')
            self.run_cmd("arch-chroot /mnt mkinitcpio -P")
            if is_uefi:
                self.run_cmd("arch-chroot /mnt grub-install --target=x86_64-efi --efi-directory=/boot --bootloader-id=EnzoOS --removable")
            else:
                self.run_cmd(f"arch-chroot /mnt grub-install --target=i386-pc {self.disk}")
            self.run_cmd("arch-chroot /mnt grub-mkconfig -o /boot/grub/grub.cfg")

            self.prog_sig.emit(100)
            self.done_sig.emit(True, "EnzoOS installed successfully! Disconnect the ISO/USB and reboot.")
        except Exception as e:
            self.done_sig.emit(False, str(e))

class EnzoInstaller(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("EnzoOS 2.1 Installer")
        self.resize(680, 520)
        self.setStyleSheet("""
            QWidget { background: #120924; color: #f5f3ff; font-size: 13px; }
            QComboBox, QLineEdit, QTextEdit { background: rgba(255,255,255,0.08); border: 1px solid #9333ea; border-radius: 8px; padding: 7px; color: white; }
            QPushButton { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #9333ea, stop:1 #ec4899); border: none; border-radius: 10px; padding: 9px 16px; font-weight: bold; color: white; }
            QProgressBar { background: rgba(255,255,255,0.1); border-radius: 8px; height: 14px; text-align: center; }
            QProgressBar::chunk { background: #a855f7; border-radius: 8px; }
        """)
        main = QVBoxLayout(self)
        self.stack = QStackedWidget()
        main.addWidget(self.stack, 1)

        # Page 1: Region & Keyboard
        p1 = QWidget(); l1 = QVBoxLayout(p1)
        l1.addWidget(QLabel("<h2>Step 1: Keyboard Layout & Timezone</h2>"))
        l1.addWidget(QLabel("Keyboard Layout (applies immediately):"))
        self.kb_box = QComboBox()
        for label, code in KEYMAPS:
            self.kb_box.addItem(label, code)
        self.kb_box.currentIndexChanged.connect(self.apply_live_kb)
        l1.addWidget(self.kb_box)
        l1.addWidget(QLabel("Timezone:"))
        self.tz_box = QComboBox()
        self.tz_box.addItems(["Europe/Paris", "Europe/London", "Europe/Berlin", "America/New_York", "America/Los_Angeles", "Asia/Tokyo", "UTC"])
        l1.addWidget(self.tz_box)
        l1.addStretch()
        b1 = QPushButton("Next: Partitioning ->"); b1.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        l1.addWidget(b1)
        self.stack.addWidget(p1)

        # Page 2: Partitioning
        p2 = QWidget(); l2 = QVBoxLayout(p2)
        l2.addWidget(QLabel("<h2>Step 2: Disk & Partitioning</h2>"))
        self.auto_radio = QRadioButton("Automatic: Erase entire disk and install EnzoOS (GPT + UEFI)")
        self.auto_radio.setChecked(True)
        self.man_radio = QRadioButton("Manual: Choose existing EFI + Root partitions (open GParted)")
        l2.addWidget(self.auto_radio)
        self.disk_box = QComboBox()
        for line in subprocess.getoutput("lsblk -dpno NAME,SIZE,MODEL | grep -E '/dev/(sd|vd|nvme)'").splitlines():
            if line.strip():
                self.disk_box.addItem(line.strip(), line.split()[0])
        l2.addWidget(self.disk_box)
        l2.addWidget(self.man_radio)
        gpart_btn = QPushButton("Open GParted Partition Manager")
        gpart_btn.clicked.connect(lambda: subprocess.Popen("gparted", shell=True))
        l2.addWidget(gpart_btn)
        row_p = QHBoxLayout()
        self.efi_in = QLineEdit(); self.efi_in.setPlaceholderText("EFI partition (e.g. /dev/nvme0n1p1)")
        self.root_in = QLineEdit(); self.root_in.setPlaceholderText("Root partition (e.g. /dev/nvme0n1p2)")
        row_p.addWidget(self.efi_in); row_p.addWidget(self.root_in)
        l2.addLayout(row_p)
        l2.addStretch()
        nav2 = QHBoxLayout()
        back2 = QPushButton("<- Back"); back2.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        next2 = QPushButton("Next: Account ->"); next2.clicked.connect(lambda: self.stack.setCurrentIndex(2))
        nav2.addWidget(back2); nav2.addWidget(next2)
        l2.addLayout(nav2)
        self.stack.addWidget(p2)

        # Page 3: Account & Install
        p3 = QWidget(); l3 = QVBoxLayout(p3)
        l3.addWidget(QLabel("<h2>Step 3: User Account & Install</h2>"))
        row_u = QHBoxLayout()
        self.user_in = QLineEdit("enzo"); self.user_in.setPlaceholderText("Username")
        self.pass_in = QLineEdit(); self.pass_in.setEchoMode(QLineEdit.Password); self.pass_in.setPlaceholderText("Password")
        self.host_in = QLineEdit("enzoos"); self.host_in.setPlaceholderText("Hostname")
        row_u.addWidget(self.user_in); row_u.addWidget(self.pass_in); row_u.addWidget(self.host_in)
        l3.addLayout(row_u)
        self.pbar = QProgressBar(); l3.addWidget(self.pbar)
        self.log_box = QTextEdit(); self.log_box.setReadOnly(True); l3.addWidget(self.log_box, 1)
        nav3 = QHBoxLayout()
        back3 = QPushButton("<- Back"); back3.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        self.inst_btn = QPushButton("Install EnzoOS Now"); self.inst_btn.clicked.connect(self.start_install)
        nav3.addWidget(back3); nav3.addWidget(self.inst_btn)
        l3.addLayout(nav3)
        self.stack.addWidget(p3)
    def apply_live_kb(self):
        code = self.kb_box.currentData()
        xkb = "gb" if code == "uk" else code.split("-")[0]
        subprocess.Popen(f"setxkbmap {xkb}", shell=True)

    def start_install(self):
        mode = "auto" if self.auto_radio.isChecked() else "manual"
        disk = self.disk_box.currentData()
        if mode == "auto" and not disk:
            QMessageBox.warning(self, "No Disk", "No target disk detected.")
            return
        if not self.user_in.text().strip() or not self.pass_in.text().strip():
            QMessageBox.warning(self, "Missing Info", "Enter a username and password.")
            return
        self.inst_btn.setEnabled(False)
        self.worker = InstallWorker(mode, disk, self.root_in.text().strip(), self.efi_in.text().strip(),
                                    self.kb_box.currentData(), self.tz_box.currentText(),
                                    self.user_in.text().strip(), self.pass_in.text().strip(), self.host_in.text().strip() or "enzoos")
        self.worker.log_sig.connect(self.log_box.append)
        self.worker.prog_sig.connect(self.pbar.setValue)
        self.worker.done_sig.connect(self.on_done)
        self.worker.start()

    def on_done(self, ok, msg):
        self.inst_btn.setEnabled(True)
        if ok:
            QMessageBox.information(self, "Installed!", msg)
        else:
            QMessageBox.critical(self, "Error", msg)

app = QApplication(sys.argv)
w = EnzoInstaller()
w.show()
sys.exit(app.exec())
