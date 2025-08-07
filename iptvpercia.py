# -*- coding: utf-8 -*-
import sys, os, requests, vlc, re, json, xml.etree.ElementTree as ET
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QLineEdit, QFileDialog, QTreeWidget, QTreeWidgetItem, QListWidget, QListWidgetItem,
    QSlider, QMessageBox, QMenu, QTabWidget, QInputDialog, QStackedWidget, QSizePolicy, QDialog
)
from PyQt6.QtGui import QPalette, QLinearGradient, QColor, QBrush, QPixmap, QIcon, QKeySequence, QAction

PASTEL_BG1, PASTEL_BG2, PASTEL_BTN, PASTEL_BTN_TXT, CONFIG_FILE = "#f8fafc", "#b5ead7", "#a7c7e7", "#444", "iptv_config.json"

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f: return json.load(f)
    return {}

def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f: json.dump(cfg, f, indent=2)

class WelcomeScreen(QWidget):
    def __init__(self, on_continue):
        super().__init__()
        layout = QVBoxLayout(self)
        title = QLabel("Laboratorio Python IPTV")
        title.setStyleSheet("font-size:28px;font-weight:bold;color:#2a2a2a;")
        desc = QLabel(
            "Bienvenido al reproductor IPTV del Laboratorio Python.\n\n"
            "Este programa te permite cargar listas M3U personalizadas, listas estándar o acceder a servicios IPTV que requieren usuario y contraseña.\n\n"
            "Puedes buscar, marcar favoritos, ver EPG, usar PiP y mucho más.\n\n"
            "Selecciona 'Continuar' para comenzar."
        )
        desc.setWordWrap(True)
        btn = QPushButton("Continuar")
        btn.setStyleSheet("font-size:18px;padding:10px 30px;background:#a7c7e7;border-radius:10px;")
        btn.clicked.connect(on_continue)
        layout.addStretch(); layout.addWidget(title, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(desc, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(btn, alignment=Qt.AlignmentFlag.AlignCenter); layout.addStretch()

class SelectScreen(QWidget):
    def __init__(self, on_custom, on_login):
        super().__init__()
        layout = QVBoxLayout(self)
        title = QLabel("Selecciona una opción para comenzar")
        title.setStyleSheet("font-size:22px;font-weight:bold;")
        btn1 = QPushButton("Ingreso personalizado")
        btn2 = QPushButton("Ingresar con usuario y contraseña")
        for btn in [btn1, btn2]:
            btn.setStyleSheet("font-size:16px;padding:10px 20px;background:#a7c7e7;border-radius:10px;")
        btn1.clicked.connect(on_custom)
        btn2.clicked.connect(on_login)
        layout.addStretch(); layout.addWidget(title, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(btn1, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(btn2, alignment=Qt.AlignmentFlag.AlignCenter); layout.addStretch()

class LoginScreen(QWidget):
    def __init__(self, on_submit):
        super().__init__()
        layout = QVBoxLayout(self)
        title = QLabel("Acceso IPTV con usuario y contraseña")
        title.setStyleSheet("font-size:20px;font-weight:bold;")
        self.url = QLineEdit(); self.url.setPlaceholderText("URL base (ej: http://servidor.com:puerto)")
        self.user = QLineEdit(); self.user.setPlaceholderText("Usuario")
        self.pwd = QLineEdit(); self.pwd.setPlaceholderText("Contraseña"); self.pwd.setEchoMode(QLineEdit.EchoMode.Password)
        btn = QPushButton("Generar y continuar")
        btn.setStyleSheet("font-size:16px;padding:8px 20px;background:#a7c7e7;border-radius:10px;")
        btn.clicked.connect(lambda: on_submit(self.url.text(), self.user.text(), self.pwd.text()))
        layout.addStretch(); layout.addWidget(title, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.url); layout.addWidget(self.user); layout.addWidget(self.pwd)
        layout.addWidget(btn, alignment=Qt.AlignmentFlag.AlignCenter); layout.addStretch()

class PlayerControls(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        self.setStyleSheet("background-color: rgba(200,200,200,120);border-radius:12px;")
        self.prev_btn, self.rew_btn, self.play_btn = QPushButton("⏮"), QPushButton("⏪"), QPushButton("⏯")
        self.fwd_btn, self.next_btn = QPushButton("⏩"), QPushButton("⏭")
        self.slider = QSlider(Qt.Orientation.Horizontal); self.slider.setRange(0, 1000)
        self.slider.setStyleSheet("QSlider::handle {background: #a7c7e7;}")
        self.volume_slider = QSlider(Qt.Orientation.Horizontal); self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(80); self.volume_slider.setFixedWidth(100)
        self.volume_slider.setToolTip("Volumen")
        self.volume_slider.setStyleSheet("QSlider::handle {background: #b5ead7;}QSlider {background: #e0e0e0;}")
        for btn in [self.prev_btn, self.rew_btn, self.play_btn, self.fwd_btn, self.next_btn]:
            btn.setStyleSheet("QPushButton {background-color: #a7c7e7;color: #444;border-radius: 8px;padding: 4px 8px;font-size: 18px;}QPushButton:hover {background-color: #b5ead7;}")
            layout.addWidget(btn)
        layout.addWidget(self.slider); layout.addWidget(QLabel("🔊")); layout.addWidget(self.volume_slider)
        self.setLayout(layout)

class PiPWindow(QWidget):
    closed = pyqtSignal(str, int, int)
    def __init__(self, media_url, controls_callback, channel_list, current_index, volume=80):
        super().__init__()
        self.setWindowTitle("PiP - IPTV")
        self.setGeometry(100, 100, 400, 225)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.vlc_instance, self.player = vlc.Instance(), vlc.Instance().media_player_new()
        self.video_frame, self.controls = QLabel(), PlayerControls(self)
        self.video_frame.setStyleSheet("background-color: black;")
        self.controls.setMaximumHeight(60); self.controls.setMinimumHeight(60)
        self.channel_list, self.current_index, self.media_url, self.controls_callback = channel_list, current_index, media_url, controls_callback
        video_layout = QVBoxLayout(); video_layout.setContentsMargins(0,0,0,0); video_layout.setSpacing(0)
        video_layout.addWidget(self.video_frame); video_layout.addWidget(self.controls); self.setLayout(video_layout)
        self.play_media(media_url)
        self.controls.play_btn.clicked.connect(self.toggle_play_pause)
        self.controls.slider.sliderMoved.connect(self.seek_position)
        self.controls.prev_btn.clicked.connect(lambda: controls_callback("prev", self))
        self.controls.next_btn.clicked.connect(lambda: controls_callback("next", self))
        self.controls.rew_btn.clicked.connect(lambda: self.skip(-10))
        self.controls.fwd_btn.clicked.connect(lambda: self.skip(10))
        self.controls.volume_slider.setValue(volume)
        self.controls.volume_slider.valueChanged.connect(self.set_volume)
        self.set_volume(volume)
        self.slider_timer = QTimer(self); self.slider_timer.timeout.connect(self.update_slider); self.slider_timer.start(500)
    def play_media(self, media_url):
        if self.player.is_playing(): self.player.stop()
        self._media = self.vlc_instance.media_new(media_url)  # Mantener referencia
        self.player.set_media(self._media)
        if sys.platform.startswith("linux"): self.player.set_xwindow(self.video_frame.winId())
        elif sys.platform == "win32": self.player.set_hwnd(int(self.video_frame.winId()))
        elif sys.platform == "darwin": self.player.set_nsobject(int(self.video_frame.winId()))
        self.player.play()
    def toggle_play_pause(self):
        self.player.pause() if self.player.is_playing() else self.player.play()
    def seek_position(self, value):
        length = self.player.get_length()
        if length > 0: self.player.set_time(int(length * value / 1000))
    def skip(self, seconds): self.player.set_time(self.player.get_time() + seconds * 1000)
    def update_slider(self):
        length = self.player.get_length()
        if length > 0:
            pos = self.player.get_time() / length
            self.controls.slider.blockSignals(True)
            self.controls.slider.setValue(int(pos * 1000))
            self.controls.slider.blockSignals(False)
        else: self.controls.slider.setValue(0)
    def set_volume(self, value): self.player.audio_set_volume(value)
    def closeEvent(self, event):
        self.slider_timer.stop()
        url, pos, vol = self.media_url, self.player.get_time(), self.controls.volume_slider.value()
        self.closed.emit(url, pos, vol)  # Emitir la señal ANTES de liberar recursos
        self.player.stop()
        self.player.release()
        self.vlc_instance.release()
        event.accept()

class IPTVPlayer(QWidget):
    def __init__(self, m3u_url=None):
        super().__init__()
        self.setWindowTitle("Laboratoryo Python IPTV by PERCIA")
        self.setGeometry(100, 100, 1000, 600)
        self.setAcceptDrops(True); self.setAutoFillBackground(True); self.set_background_gradient()
        self.config = load_config()
        self.favorites = set(self.config.get("favorites", []))
        self.recents = self.config.get("recents", []); self.last_volume = self.config.get("last_volume", 80)
        self.last_channel = self.config.get("last_channel", None); self.epg_data = {}; self.epg_loaded = False
        self.vlc_instance, self.player = vlc.Instance(), vlc.Instance().media_player_new()
        self.channels_by_category, self.current_channel_url, self.is_fullscreen = {}, None, False
        self.pip_window, self.channel_items, self.current_index = None, [], -1
        main_layout, top_layout, center_layout, bottom_layout = QVBoxLayout(self), QHBoxLayout(), QHBoxLayout(), QHBoxLayout()
        self.url_entry = QLineEdit(); self.url_entry.setPlaceholderText("URL M3U/M3U8")
        btn_load_url, btn_load_file = QPushButton("Cargar URL"), QPushButton("Abrir Archivo M3U")
        btn_load_epg = QPushButton("Cargar EPG")
        self.recents_menu, self.btn_recents = QMenu("Recientes"), QPushButton("Recientes")
        self.btn_recents.setMenu(self.recents_menu); self.update_recents_menu()
        for btn in [btn_load_url, btn_load_file, btn_load_epg, self.btn_recents]:
            btn.setStyleSheet(f"QPushButton {{background-color: {PASTEL_BTN};color: {PASTEL_BTN_TXT};border-radius: 12px;padding: 8px 16px;font-weight: bold;}}QPushButton:hover {{background-color: {PASTEL_BG2};}}")
        btn_load_url.clicked.connect(self.load_url); btn_load_file.clicked.connect(self.load_file); btn_load_epg.clicked.connect(self.load_epg)
        top_layout.addWidget(QLabel("URL M3U/M3U8:")); top_layout.addWidget(self.url_entry)
        top_layout.addWidget(btn_load_url); top_layout.addWidget(btn_load_file)
        top_layout.addWidget(btn_load_epg); top_layout.addWidget(self.btn_recents)
        self.tabs = QTabWidget()
        self.channel_list = QTreeWidget()
        self.channel_list.setHeaderHidden(True)
        self.fav_list = QListWidget()
        self.channel_list.itemClicked.connect(self.on_channel_tree_select)
        self.fav_list.itemClicked.connect(self.on_fav_select)
        self.tabs.addTab(self.channel_list, "Canales")
        self.tabs.addTab(self.fav_list, "Favoritos")
        self.video_frame = QLabel("Aquí se mostrará el video")
        self.video_frame.setStyleSheet("background-color: black; color: white; font-size: 18px;")
        self.video_frame.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.search_entry = QLineEdit(); self.search_entry.setPlaceholderText("Buscar canal...")
        self.search_entry.textChanged.connect(self.filter_channels)
        center_left_layout = QVBoxLayout(); center_left_layout.addWidget(self.search_entry); center_left_layout.addWidget(self.tabs)
        center_layout.addLayout(center_left_layout, 2)
        self.video_container = QWidget()
        video_layout = QVBoxLayout(self.video_container)
        video_layout.setContentsMargins(0,0,0,0); video_layout.setSpacing(0)
        video_layout.addWidget(self.video_frame)
        center_layout.addWidget(self.video_container, 5)
        self.fullscreen_container = None
        self.fullscreen_layout = None
        self.original_center_layout = center_layout
        self.original_video_container_index = center_layout.indexOf(self.video_container)
        self.controls = PlayerControls(self)
        self.controls.setMaximumHeight(60); self.controls.setMinimumHeight(60); self.controls.setVisible(True)
        self.controls.play_btn.clicked.connect(self.toggle_play_pause)
        self.controls.slider.sliderMoved.connect(self.seek_position)
        self.controls.prev_btn.clicked.connect(lambda: self.channel_skip(-1))
        self.controls.next_btn.clicked.connect(lambda: self.channel_skip(1))
        self.controls.rew_btn.clicked.connect(lambda: self.skip(-10))
        self.controls.fwd_btn.clicked.connect(lambda: self.skip(10))
        self.controls.volume_slider.valueChanged.connect(self.set_volume)
        self.controls.volume_slider.setValue(self.last_volume); self.set_volume(self.last_volume)
        self.slider_timer = QTimer(self); self.slider_timer.timeout.connect(self.update_slider); self.slider_timer.start(500)
        self.exit_btn, self.max_btn, self.pip_btn = QPushButton("Salir"), QPushButton("Pantalla Completa"), QPushButton("Modo PiP")
        for btn in [self.exit_btn, self.max_btn, self.pip_btn]:
            btn.setStyleSheet(f"QPushButton {{background-color: {PASTEL_BTN};color: {PASTEL_BTN_TXT};border-radius: 12px;padding: 8px 16px;font-weight: bold;}}QPushButton:hover {{background-color: {PASTEL_BG2};}}")
        self.exit_btn.clicked.connect(QApplication.quit); self.max_btn.clicked.connect(self.toggle_fullscreen); self.pip_btn.clicked.connect(self.open_pip)
        self.cast_btn = QPushButton("Transmitir")
        self.cast_btn.setStyleSheet(f"QPushButton {{background-color: {PASTEL_BTN};color: {PASTEL_BTN_TXT};border-radius: 12px;padding: 8px 16px;font-weight: bold;}}QPushButton:hover {{background-color: {PASTEL_BG2};}}")
        self.cast_btn.clicked.connect(self.cast_to_chromecast)
        bottom_layout.addWidget(self.exit_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        bottom_layout.addWidget(self.pip_btn)
        bottom_layout.addWidget(self.max_btn)
        bottom_layout.addWidget(self.cast_btn)
        bottom_layout.addStretch()
        main_layout.addLayout(top_layout); main_layout.addLayout(center_layout)
        main_layout.addWidget(self.controls); main_layout.addLayout(bottom_layout)
        self.leyenda = QLabel("Diseño Grafico y Mod  by Charly")
        self.leyenda.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.leyenda.setStyleSheet("color: #666; font-size: 12px; margin-top: 8px;")
        main_layout.addWidget(self.leyenda); self.setLayout(main_layout)
        self.shortcut_play = QAction(self); self.shortcut_play.setShortcut(QKeySequence("Space"))
        self.shortcut_play.triggered.connect(self.toggle_play_pause); self.addAction(self.shortcut_play)
        self.shortcut_full = QAction(self); self.shortcut_full.setShortcut(QKeySequence("F"))
        self.shortcut_full.triggered.connect(self.toggle_fullscreen); self.addAction(self.shortcut_full)
        self.shortcut_next = QAction(self); self.shortcut_next.setShortcut(QKeySequence("N"))
        self.shortcut_next.triggered.connect(lambda: self.channel_skip(1)); self.addAction(self.shortcut_next)
        self.shortcut_prev = QAction(self); self.shortcut_prev.setShortcut(QKeySequence("P"))
        self.shortcut_prev.triggered.connect(lambda: self.channel_skip(-1)); self.addAction(self.shortcut_prev)
        self.shortcut_volup = QAction(self); self.shortcut_volup.setShortcut(QKeySequence("Up"))
        self.shortcut_volup.triggered.connect(lambda: self.controls.volume_slider.setValue(min(100, self.controls.volume_slider.value()+5))); self.addAction(self.shortcut_volup)
        self.shortcut_voldown = QAction(self); self.shortcut_voldown.setShortcut(QKeySequence("Down"))
        self.shortcut_voldown.triggered.connect(lambda: self.controls.volume_slider.setValue(max(0, self.controls.volume_slider.value()-5))); self.addAction(self.shortcut_voldown)
        self.setAcceptDrops(True)
        if m3u_url:
            self.url_entry.setText(m3u_url)
            self.load_url()
        elif self.last_channel: self.play_media(self.last_channel)
    def dragEnterEvent(self, event): 
        if event.mimeData().hasUrls(): event.acceptProposedAction()
    def dropEvent(self, event):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path.lower().endswith((".m3u", ".m3u8")): self.load_file_from_path(path)
    def load_file_from_path(self, path):
        self.url_entry.setText(path)
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as f: content = f.read()
            self.parse_m3u(content); self.add_recent(path)
        except Exception as e: QMessageBox.critical(self, "Error", f"No se pudo leer el archivo: {e}")
    def update_recents_menu(self):
        self.recents_menu.clear()
        for entry in self.recents:
            act = QAction(entry, self)
            act.triggered.connect(lambda checked, e=entry: self.load_recent(e))
            self.recents_menu.addAction(act)
    def add_recent(self, entry):
        if entry not in self.recents:
            self.recents.insert(0, entry); self.recents = self.recents[:10]
            self.config["recents"] = self.recents; save_config(self.config); self.update_recents_menu()
    def load_recent(self, entry):
        if entry.startswith("http"): self.url_entry.setText(entry); self.load_url()
        else: self.load_file_from_path(entry)
    def set_background_gradient(self):
        palette = QPalette(); gradient = QLinearGradient(0, 0, 0, self.height())
        gradient.setColorAt(0.0, QColor(PASTEL_BG1)); gradient.setColorAt(1.0, QColor(PASTEL_BG2))
        palette.setBrush(QPalette.ColorRole.Window, QBrush(gradient)); self.setPalette(palette)
    def resizeEvent(self, event): self.set_background_gradient(); super().resizeEvent(event)
    def load_url(self):
        url = self.url_entry.text().strip()
        if not url: QMessageBox.warning(self, "Advertencia", "Por favor, introduce una URL."); return
        try:
            if url.endswith(('.m3u8', '.ts', '.mp4', '.mov', '.avi', '.mkv', '.webm')):
                self.channels_by_category = {"Stream Directo": [{"name": os.path.basename(url), "url": url}]}
                self.update_channel_list(); self.play_media(url); self.add_recent(url)
            else:
                response = requests.get(url, timeout=15); response.raise_for_status()
                self.parse_m3u(response.text); self.add_recent(url)
        except Exception as e: QMessageBox.critical(self, "Error", f"No se pudo cargar la URL: {e}")
    def load_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Abrir archivo M3U", "", "Archivos M3U (*.m3u *.m3u8);;Todos los archivos (*)")
        if file_path: self.load_file_from_path(file_path)
    def load_epg(self):
        epg_path, _ = QFileDialog.getOpenFileName(self, "Cargar archivo EPG XMLTV", "", "Archivos XMLTV (*.xml *.xmltv);;Todos los archivos (*)")
        if epg_path:
            try:
                tree = ET.parse(epg_path); root = tree.getroot(); self.epg_data = {}
                for ch in root.findall("channel"):
                    id_ = ch.attrib.get("id"); display_name = ch.findtext("display-name")
                    self.epg_data[id_] = {"name": display_name, "programs": []}
                for prog in root.findall("programme"):
                    ch_id = prog.attrib.get("channel"); start = prog.attrib.get("start")
                    stop = prog.attrib.get("stop"); title = prog.findtext("title")
                    if ch_id in self.epg_data:
                        self.epg_data[ch_id]["programs"].append({"start": start, "stop": stop, "title": title})
                self.epg_loaded = True; QMessageBox.information(self, "EPG", "EPG cargado correctamente.")
            except Exception as e: QMessageBox.critical(self, "EPG", f"Error al cargar EPG: {e}")
    def parse_m3u(self, content):
        self.channels_by_category = {"Sin Categoría": []}
        lines = content.splitlines(); current_name, current_group, current_logo, current_tvgid = "Unknown Channel", "Sin Categoría", "", ""
        self.channel_items = []
        for line in lines:
            line = line.strip()
            if line.startswith("#EXTINF:"):
                name_match = re.search(r'#EXTINF:.*,(.+)', line)
                current_name = name_match.group(1).strip() if name_match else "Unknown Channel"
                group_match = re.search(r'group-title="([^"]+)"', line)
                current_group = group_match.group(1).strip() if group_match else "Sin Categoría"
                logo_match = re.search(r'tvg-logo="([^"]+)"', line)
                current_logo = logo_match.group(1) if logo_match else ""
                tvgid_match = re.search(r'tvg-id="([^"]+)"', line)
                current_tvgid = tvgid_match.group(1) if tvgid_match else ""
                if current_group not in self.channels_by_category: self.channels_by_category[current_group] = []
            elif line.startswith("http") or line.startswith("https://"):
                if current_name != "Unknown Channel":
                    ch = {"name": current_name, "url": line, "logo": current_logo, "tvgid": current_tvgid}
                    self.channels_by_category[current_group].append(ch); self.channel_items.append(ch)
                current_name, current_group, current_logo, current_tvgid = "Unknown Channel", "Sin Categoría", "", ""
        self.update_channel_list()
    def update_channel_list(self):
        self.channel_list.clear()
        for category in sorted(self.channels_by_category.keys()):
            channels = self.channels_by_category[category]
            if channels:
                group_item = QTreeWidgetItem([category])
                for channel in sorted(channels, key=lambda c: c["name"].lower()):
                    ch_item = QTreeWidgetItem([channel["name"]])
                    ch_item.setData(0, Qt.ItemDataRole.UserRole, channel["url"])
                    if channel.get("logo"):
                        try:
                            pixmap = QPixmap(channel["logo"])
                            if not pixmap.isNull():
                                ch_item.setIcon(0, QIcon(pixmap.scaled(32, 32, Qt.AspectRatioMode.KeepAspectRatio)))
                        except Exception:
                            pass
                    group_item.addChild(ch_item)
                self.channel_list.addTopLevelItem(group_item)
                group_item.setExpanded(False)
        self.fav_list.clear()
        for ch in self.channel_items:
            if ch["url"] in self.favorites:
                item = self.channel_item_widget(ch, favorite=True)
                self.fav_list.addItem(item)
    def channel_item_widget(self, channel, favorite=False):
        name, url, logo = channel["name"], channel["url"], channel.get("logo", "")
        item = QListWidgetItem(); text = "⭐ " + name if favorite or url in self.favorites else name
        item.setText(text); item.setData(Qt.ItemDataRole.UserRole, url)
        if logo:
            try:
                if not logo.startswith("http"):
                    pixmap = QPixmap(logo)
                    if not pixmap.isNull():
                        item.setIcon(QIcon(pixmap.scaled(32, 32, Qt.AspectRatioMode.KeepAspectRatio)))
            except Exception: pass
        return item
    def on_channel_tree_select(self, item, column):
        url = item.data(0, Qt.ItemDataRole.UserRole)
        if url:
            self.current_index = self.find_channel_index(url)
            self.play_media(url)
            self.last_channel = url; self.config["last_channel"] = url; save_config(self.config)
    def on_fav_select(self, item):
        url = item.data(Qt.ItemDataRole.UserRole)
        if url:
            self.current_index = self.find_channel_index(url)
            self.play_media(url)
            self.last_channel = url; self.config["last_channel"] = url; save_config(self.config)
    def find_channel_index(self, url):
        for idx, ch in enumerate(self.channel_items):
            if ch["url"] == url: return idx
        return -1
    def play_media(self, media_url, pos=0, volume=None):
        if self.player.is_playing(): self.player.stop()
        self._media = self.vlc_instance.media_new(media_url)
        self.player.set_media(self._media)
        if sys.platform.startswith("linux"): self.player.set_xwindow(self.video_frame.winId())
        elif sys.platform == "win32": self.player.set_hwnd(int(self.video_frame.winId()))
        elif sys.platform == "darwin": self.player.set_nsobject(int(self.video_frame.winId()))
        self.player.play(); self.current_channel_url = media_url; self.video_frame.setText("Cargando video...")
        if pos > 0: QTimer.singleShot(500, lambda: self.player.set_time(pos))
        if volume is not None: self.set_volume(volume)
        QTimer.singleShot(1000, self.show_tracks)
    def show_tracks(self):
        tracks = self.player.video_get_spu_description()
        if tracks and len(tracks) > 1:
            menu = QMenu("Subtítulos", self)
            for idx, (track_id, name) in enumerate(tracks):
                act = QAction(name, self); act.setCheckable(True)
                act.setChecked(self.player.video_get_spu() == track_id)
                act.triggered.connect(lambda checked, tid=track_id: self.player.video_set_spu(tid))
                menu.addAction(act)
            menu.popup(self.mapToGlobal(self.video_frame.pos()))
        audios = self.player.audio_get_track_description()
        if audios and len(audios) > 1:
            menu = QMenu("Audio", self)
            for idx, (track_id, name) in enumerate(audios):
                act = QAction(name, self); act.setCheckable(True)
                act.setChecked(self.player.audio_get_track() == track_id)
                act.triggered.connect(lambda checked, tid=track_id: self.player.audio_set_track(tid))
                menu.addAction(act)
            menu.popup(self.mapToGlobal(self.video_frame.pos()))
    def contextMenuEvent(self, event):
        item = self.channel_list.itemAt(self.channel_list.viewport().mapFrom(self, event.pos()))
        if item and item.data(0, Qt.ItemDataRole.UserRole):
            url = item.data(0, Qt.ItemDataRole.UserRole); menu = QMenu(self)
            if url in self.favorites:
                act = QAction("Quitar de Favoritos", self)
                act.triggered.connect(lambda: self.toggle_favorite(url, False))
            else:
                act = QAction("Agregar a Favoritos", self)
                act.triggered.connect(lambda: self.toggle_favorite(url, True))
            menu.addAction(act); menu.exec(event.globalPos())
    def toggle_favorite(self, url, add=True):
        if add: self.favorites.add(url)
        else: self.favorites.discard(url)
        self.config["favorites"] = list(self.favorites); save_config(self.config); self.update_channel_list()
    def filter_channels(self, text):
        text = text.lower(); self.channel_list.clear()
        for category in sorted(self.channels_by_category.keys()):
            channels = self.channels_by_category[category]
            filtered = [c for c in channels if text in c["name"].lower()]
            if filtered:
                group_item = QTreeWidgetItem([category])
                for channel in sorted(filtered, key=lambda c: c["name"].lower()):
                    ch_item = QTreeWidgetItem([channel["name"]])
                    ch_item.setData(0, Qt.ItemDataRole.UserRole, channel["url"])
                    if channel.get("logo"):
                        try:
                            pixmap = QPixmap(channel["logo"])
                            if not pixmap.isNull():
                                ch_item.setIcon(0, QIcon(pixmap.scaled(32, 32, Qt.AspectRatioMode.KeepAspectRatio)))
                        except Exception:
                            pass
                    group_item.addChild(ch_item)
                self.channel_list.addTopLevelItem(group_item)
                group_item.setExpanded(True)
    def set_volume(self, value):
        self.player.audio_set_volume(value)
        self.last_volume = value; self.config["last_volume"] = value; save_config(self.config)
    def seek_position(self, value):
        length = self.player.get_length()
        if length > 0: self.player.set_time(int(length * value / 1000))
    def skip(self, seconds): self.player.set_time(self.player.get_time() + seconds * 1000)
    def update_slider(self):
        length = self.player.get_length()
        if length > 0:
            pos = self.player.get_time() / length
            self.controls.slider.blockSignals(True)
            self.controls.slider.setValue(int(pos * 1000))
            self.controls.slider.blockSignals(False)
        else: self.controls.slider.setValue(0)
    def channel_skip(self, direction):
        if not self.channel_items: return
        if self.current_index == -1: self.current_index = 0
        else: self.current_index = (self.current_index + direction) % len(self.channel_items)
        channel = self.channel_items[self.current_index]; self.play_media(channel["url"])
    def toggle_fullscreen(self):
        if not self.is_fullscreen:
            self.showFullScreen()
            self.is_fullscreen = True
            self.max_btn.setText("Salir Pantalla Completa")
            self.tabs.hide()
            self.search_entry.hide()
            self.leyenda.hide()
            self.fullscreen_container = QWidget()
            self.fullscreen_layout = QVBoxLayout(self.fullscreen_container)
            self.fullscreen_layout.setContentsMargins(0, 0, 0, 0)
            self.fullscreen_layout.setSpacing(0)
            self.video_container.setParent(None)
            self.controls.setParent(None)
            self.fullscreen_layout.addWidget(self.video_container, stretch=1)
            self.fullscreen_layout.addWidget(self.controls, stretch=0)
            self.layout().addWidget(self.fullscreen_container)
        else:
            self.showNormal()
            self.is_fullscreen = False
            self.max_btn.setText("Pantalla Completa")
            self.tabs.show()
            self.search_entry.show()
            self.leyenda.show()
            self.fullscreen_layout.removeWidget(self.video_container)
            self.fullscreen_layout.removeWidget(self.controls)
            self.fullscreen_container.setParent(None)
            self.original_center_layout.insertWidget(1, self.video_container, 5)
            self.layout().addWidget(self.controls)
    def open_pip(self):
        if self.current_channel_url:
            self.stop()
            if self.pip_window is None or not self.pip_window.isVisible():
                pos, vol = self.player.get_time(), self.controls.volume_slider.value()
                self.pip_window = PiPWindow(self.current_channel_url, self.pip_controls_callback, self.channel_items, self.current_index, volume=vol)
                self.pip_window.closed.connect(self.on_pip_closed); self.pip_window.show()
            else: self.pip_window.activateWindow()
        else: QMessageBox.information(self, "PiP", "Primero selecciona y reproduce un canal.")
    def on_pip_closed(self, url, pos, vol):
        self.pip_window = None
        self.play_media(url, pos, vol)
    def pip_controls_callback(self, action, pip_window):
        if action == "prev": pip_window.current_index = (pip_window.current_index - 1) % len(pip_window.channel_list)
        elif action == "next": pip_window.current_index = (pip_window.current_index + 1) % len(pip_window.channel_list)
        channel = pip_window.channel_list[pip_window.current_index]
        pip_window.media_url = channel["url"]; pip_window.play_media(channel["url"])
    def stop(self): self.player.stop(); self.video_frame.setText("Aquí se mostrará el video")
    def toggle_play_pause(self):
        if self.player.is_playing(): self.player.pause()
        else: self.player.play()
    def cast_to_chromecast(self):
        import pychromecast
        class DeviceDialog(QDialog):
            def __init__(self, parent=None):
                super().__init__(parent)
                self.setWindowTitle("Seleccionar dispositivo Chromecast/AndroidTV")
                self.setMinimumWidth(350)
                self.selected = None
                self.layout = QVBoxLayout(self)
                self.label = QLabel("Buscando dispositivos en la red...")
                self.list = QListWidget()
                self.refresh_btn = QPushButton("🔄 Refrescar")
                self.ok_btn = QPushButton("Conectar")
                self.ok_btn.setEnabled(False)
                btn_layout = QHBoxLayout()
                btn_layout.addWidget(self.refresh_btn)
                btn_layout.addWidget(self.ok_btn)
                self.layout.addWidget(self.label)
                self.layout.addWidget(self.list)
                self.layout.addLayout(btn_layout)
                self.refresh_btn.clicked.connect(self.refresh)
                self.ok_btn.clicked.connect(self.accept)
                self.list.itemSelectionChanged.connect(self.enable_ok)
                self.chromecasts = []
                self.browser = None
                self.zeroconf = None
                self.refresh()

            def refresh(self):
                self.label.setText("Buscando dispositivos en la red...")
                QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
                self.list.clear()
                if self.browser:
                    try:
                        pychromecast.discovery.stop_discovery(self.browser)
                    except Exception:
                        pass
                if self.zeroconf:
                    try:
                        self.zeroconf.close()
                    except Exception:
                        pass
                from zeroconf import Zeroconf
                self.zeroconf = Zeroconf()
                try:
                    self.chromecasts, self.browser = pychromecast.get_chromecasts(timeout=7, zconf=self.zeroconf)
                    if not self.chromecasts:
                        self.label.setText("No se encontraron dispositivos. Verifica que estén encendidos y en la misma red.")
                    else:
                        self.label.setText("Selecciona un dispositivo para transmitir:")
                        for cc in self.chromecasts:
                            try:
                                friendly_name = getattr(cc, "name", None)
                                if not friendly_name and hasattr(cc, "device"):
                                    friendly_name = getattr(cc.device, "friendly_name", None)
                                if friendly_name:
                                    self.list.addItem(friendly_name)
                            except Exception:
                                continue
                except Exception as e:
                    self.label.setText(f"Error al buscar dispositivos: {e}")
                finally:
                    QApplication.restoreOverrideCursor()
                self.ok_btn.setEnabled(False)

            def enable_ok(self):
                self.ok_btn.setEnabled(bool(self.list.selectedItems()))

            def get_selected(self):
                idx = self.list.currentRow()
                if idx >= 0 and idx < len(self.chromecasts):
                    return self.chromecasts[idx]
                return None

            def accept(self):
                self.selected = self.get_selected()
                super().accept()

            def reject(self):
                super().reject()

            def closeEvent(self, event):
                if self.browser:
                    try:
                        pychromecast.discovery.stop_discovery(self.browser)
                    except Exception:
                        pass
                if self.zeroconf:
                    try:
                        self.zeroconf.close()
                    except Exception:
                        pass
                event.accept()

        dlg = DeviceDialog(self)
        if not dlg.exec():
            return
        cast = dlg.selected
        if not cast:
            QMessageBox.warning(self, "Transmitir", "No seleccionaste ningún dispositivo.")
            return
        cast.wait()
        url = self.current_channel_url
        if not url:
            QMessageBox.warning(self, "Transmitir", "No hay canal en reproducción.")
            return
        if url.endswith(".m3u8"):
            mime = "application/vnd.apple.mpegurl"
        elif url.endswith(".mp4"):
            mime = "video/mp4"
        elif url.endswith(".ts"):
            mime = "video/mp2t"
        else:
            mime = "video/mp4"
        mc = cast.media_controller
        mc.play_media(url, mime)
        mc.block_until_active()
        QMessageBox.information(self, "Transmitir", f"Transmitiendo en: {cast.name}")

class MainWindow(QStackedWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Laboratorio Python IPTV")
        self.setMinimumSize(900, 600)
        self.welcome = WelcomeScreen(self.goto_select)
        self.select = SelectScreen(self.load_custom, self.goto_login)
        self.login = LoginScreen(self.login_submit)
        self.player = None
        self.addWidget(self.welcome)
        self.addWidget(self.select)
        self.addWidget(self.login)
        self.setCurrentWidget(self.welcome)

    def goto_select(self):
        self.setCurrentWidget(self.select)

    def load_custom(self):
        self.start_player(None)

    def goto_login(self):
        self.setCurrentWidget(self.login)

    def login_submit(self, url, user, pwd):
        if not url or not user or not pwd:
            QMessageBox.warning(self, "Faltan datos", "Por favor, completa todos los campos.")
            return
        m3u_url = f"{url.rstrip('/')}/get.php?username={user}&password={pwd}&type=m3u"
        self.start_player(m3u_url)

    def start_player(self, m3u_url):
        if self.player:
            self.removeWidget(self.player)
            self.player.deleteLater()
        self.player = IPTVPlayer(m3u_url)
        self.addWidget(self.player)
        self.setCurrentWidget(self.player)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    mw = MainWindow()
    mw.show()
    sys.exit(app.exec())
    
