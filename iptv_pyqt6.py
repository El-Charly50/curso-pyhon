import sys
import os
import requests
import vlc
import re
import json
import xml.etree.ElementTree as ET
from PyQt6.QtCore import Qt, QTimer, QEvent, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QLineEdit, QFileDialog, QListWidget, QListWidgetItem, QSlider, QMessageBox,
    QMenu, QTabWidget, QInputDialog
)
from PyQt6.QtGui import QPalette, QLinearGradient, QColor, QBrush, QPixmap, QIcon, QKeySequence, QAction

PASTEL_BG1 = "#f8fafc"
PASTEL_BG2 = "#b5ead7"
PASTEL_BTN = "#a7c7e7"
PASTEL_BTN_TXT = "#444"
CONFIG_FILE = "iptv_config.json"

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

class PlayerControls(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        self.setStyleSheet("""
            background-color: rgba(200, 200, 200, 120);
            border-radius: 12px;
        """)
        self.prev_btn = QPushButton("⏮")
        self.rew_btn = QPushButton("⏪")
        self.play_btn = QPushButton("⏯")
        self.fwd_btn = QPushButton("⏩")
        self.next_btn = QPushButton("⏭")
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 1000)
        self.slider.setSingleStep(1)
        self.slider.setStyleSheet("QSlider::handle {background: #a7c7e7;}")
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(80)
        self.volume_slider.setFixedWidth(100)
        self.volume_slider.setToolTip("Volumen")
        self.volume_slider.setStyleSheet("""
            QSlider::handle {background: #b5ead7;}
            QSlider {background: #e0e0e0;}
        """)
        for btn in [self.prev_btn, self.rew_btn, self.play_btn, self.fwd_btn, self.next_btn]:
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #a7c7e7;
                    color: #444;
                    border-radius: 8px;
                    padding: 4px 8px;
                    font-size: 18px;
                }
                QPushButton:hover {
                    background-color: #b5ead7;
                }
            """)
            layout.addWidget(btn)
        layout.addWidget(self.slider)
        layout.addWidget(QLabel("🔊"))
        layout.addWidget(self.volume_slider)
        self.setLayout(layout)

class PiPWindow(QWidget):
    closed = pyqtSignal(str, int, int)
    def __init__(self, media_url, controls_callback, channel_list, current_index, volume=80):
        super().__init__()
        self.setWindowTitle("PiP - IPTV")
        self.setGeometry(100, 100, 400, 225)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.vlc_instance = vlc.Instance()
        self.player = self.vlc_instance.media_player_new()
        self.video_frame = QLabel()
        self.video_frame.setStyleSheet("background-color: black;")
        self.controls = PlayerControls(self)
        self.controls.setMaximumHeight(60)
        self.controls.setMinimumHeight(60)
        self.controls.setVisible(True)
        self.channel_list = channel_list
        self.current_index = current_index
        self.media_url = media_url
        self.controls_callback = controls_callback

        video_layout = QVBoxLayout()
        video_layout.setContentsMargins(0, 0, 0, 0)
        video_layout.setSpacing(0)
        video_layout.addWidget(self.video_frame)
        video_layout.addWidget(self.controls)
        self.setLayout(video_layout)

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
        self.slider_timer = QTimer(self)
        self.slider_timer.timeout.connect(self.update_slider)
        self.slider_timer.start(500)

    def play_media(self, media_url):
        if self.player.is_playing():
            self.player.stop()
        media = self.vlc_instance.media_new(media_url)
        self.player.set_media(media)
        if sys.platform.startswith("linux"):
            self.player.set_xwindow(self.video_frame.winId())
        elif sys.platform == "win32":
            self.player.set_hwnd(int(self.video_frame.winId()))
        elif sys.platform == "darwin":
            self.player.set_nsobject(int(self.video_frame.winId()))
        self.player.play()

    def toggle_play_pause(self):
        if self.player.is_playing():
            self.player.pause()
        else:
            self.player.play()

    def seek_position(self, value):
        length = self.player.get_length()
        if length > 0:
            self.player.set_time(int(length * value / 1000))

    def skip(self, seconds):
        cur = self.player.get_time()
        self.player.set_time(cur + seconds * 1000)

    def update_slider(self):
        length = self.player.get_length()
        if length > 0:
            pos = self.player.get_time() / length
            self.controls.slider.blockSignals(True)
            self.controls.slider.setValue(int(pos * 1000))
            self.controls.slider.blockSignals(False)
        else:
            self.controls.slider.setValue(0)

    def set_volume(self, value):
        self.player.audio_set_volume(value)

    def closeEvent(self, event):
        self.slider_timer.stop()
        url = self.media_url
        pos = self.player.get_time()
        vol = self.controls.volume_slider.value()
        self.player.stop()
        self.player.release()
        self.vlc_instance.release()
        self.closed.emit(url, pos, vol)
        event.accept()

class IPTVPlayer(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Laboratoryo Python IPTV by PERCIA")
        self.setGeometry(100, 100, 1000, 600)
        self.setAcceptDrops(True)
        self.setAutoFillBackground(True)
        self.set_background_gradient()

        # Configuración y favoritos
        self.config = load_config()
        self.favorites = set(self.config.get("favorites", []))
        self.recents = self.config.get("recents", [])
        self.last_volume = self.config.get("last_volume", 80)
        self.last_channel = self.config.get("last_channel", None)
        self.epg_data = {}
        self.epg_loaded = False

        self.vlc_instance = vlc.Instance()
        self.player = self.vlc_instance.media_player_new()

        self.channels_by_category = {}
        self.current_channel_url = None
        self.is_fullscreen = False
        self.pip_window = None
        self.channel_items = []
        self.current_index = -1

        # Layouts
        main_layout = QVBoxLayout(self)
        top_layout = QHBoxLayout()
        center_layout = QHBoxLayout()
        bottom_layout = QHBoxLayout()

        # --- Top controls ---
        self.url_entry = QLineEdit()
        self.url_entry.setPlaceholderText("URL M3U/M3U8")
        btn_load_url = QPushButton("Cargar URL")
        btn_load_url.clicked.connect(self.load_url)
        btn_load_file = QPushButton("Abrir Archivo M3U")
        btn_load_file.clicked.connect(self.load_file)
        btn_load_epg = QPushButton("Cargar EPG")
        btn_load_epg.clicked.connect(self.load_epg)
        self.recents_menu = QMenu("Recientes")
        self.btn_recents = QPushButton("Recientes")
        self.btn_recents.setMenu(self.recents_menu)
        self.update_recents_menu()

        for btn in [btn_load_url, btn_load_file, btn_load_epg, self.btn_recents]:
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {PASTEL_BTN};
                    color: {PASTEL_BTN_TXT};
                    border-radius: 12px;
                    padding: 8px 16px;
                    font-weight: bold;
                }}
                QPushButton:hover {{
                    background-color: {PASTEL_BG2};
                }}
            """)

        top_layout.addWidget(QLabel("URL M3U/M3U8:"))
        top_layout.addWidget(self.url_entry)
        top_layout.addWidget(btn_load_url)
        top_layout.addWidget(btn_load_file)
        top_layout.addWidget(btn_load_epg)
        top_layout.addWidget(self.btn_recents)

        # --- Center: pestañas de canales ---
        self.tabs = QTabWidget()
        self.channel_list = QListWidget()
        self.channel_list.itemClicked.connect(self.on_channel_select)
        self.fav_list = QListWidget()
        self.fav_list.itemClicked.connect(self.on_fav_select)
        self.tabs.addTab(self.channel_list, "Canales")
        self.tabs.addTab(self.fav_list, "Favoritos")

        self.video_frame = QLabel("Aquí se mostrará el video")
        self.video_frame.setStyleSheet("background-color: black; color: white; font-size: 18px;")
        self.video_frame.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Barra de búsqueda
        self.search_entry = QLineEdit()
        self.search_entry.setPlaceholderText("Buscar canal...")
        self.search_entry.textChanged.connect(self.filter_channels)

        center_left_layout = QVBoxLayout()
        center_left_layout.addWidget(self.search_entry)
        center_left_layout.addWidget(self.tabs)
        center_layout.addLayout(center_left_layout, 2)

        # Contenedor para video
        self.video_container = QWidget()
        video_layout = QVBoxLayout(self.video_container)
        video_layout.setContentsMargins(0, 0, 0, 0)
        video_layout.setSpacing(0)
        video_layout.addWidget(self.video_frame)
        center_layout.addWidget(self.video_container, 5)

        # --- Controles clásicos y barra de progreso (fuera del área de video) ---
        self.controls = PlayerControls(self)
        self.controls.setMaximumHeight(60)
        self.controls.setMinimumHeight(60)
        self.controls.setVisible(True)
        self.controls.play_btn.clicked.connect(self.toggle_play_pause)
        self.controls.slider.sliderMoved.connect(self.seek_position)
        self.controls.prev_btn.clicked.connect(lambda: self.channel_skip(-1))
        self.controls.next_btn.clicked.connect(lambda: self.channel_skip(1))
        self.controls.rew_btn.clicked.connect(lambda: self.skip(-10))
        self.controls.fwd_btn.clicked.connect(lambda: self.skip(10))
        self.controls.volume_slider.valueChanged.connect(self.set_volume)
        self.controls.volume_slider.setValue(self.last_volume)
        self.set_volume(self.last_volume)

        self.slider_timer = QTimer(self)
        self.slider_timer.timeout.connect(self.update_slider)
        self.slider_timer.start(500)

        # --- Bottom controls ---
        self.exit_btn = QPushButton("Salir")
        self.exit_btn.clicked.connect(self.close)
        self.max_btn = QPushButton("Pantalla Completa")
        self.max_btn.clicked.connect(self.toggle_fullscreen)
        self.pip_btn = QPushButton("Modo PiP")
        self.pip_btn.clicked.connect(self.open_pip)

        for btn in [self.exit_btn, self.max_btn, self.pip_btn]:
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {PASTEL_BTN};
                    color: {PASTEL_BTN_TXT};
                    border-radius: 12px;
                    padding: 8px 16px;
                    font-weight: bold;
                }}
                QPushButton:hover {{
                    background-color: {PASTEL_BG2};
                }}
            """)

        bottom_layout.addWidget(self.exit_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        bottom_layout.addWidget(self.pip_btn)
        bottom_layout.addWidget(self.max_btn)
        bottom_layout.addStretch()

        # --- Ensamblar layouts ---
        main_layout.addLayout(top_layout)
        main_layout.addLayout(center_layout)
        main_layout.addWidget(self.controls)
        main_layout.addLayout(bottom_layout)

        # Leyenda inferior
        self.leyenda = QLabel("Diseño Grafico y Mod  by Charly")
        self.leyenda.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.leyenda.setStyleSheet("color: #666; font-size: 12px; margin-top: 8px;")
        main_layout.addWidget(self.leyenda)

        self.setLayout(main_layout)

        # Atajos de teclado
        self.shortcut_play = QAction(self)
        self.shortcut_play.setShortcut(QKeySequence("Space"))
        self.shortcut_play.triggered.connect(self.toggle_play_pause)
        self.addAction(self.shortcut_play)
        self.shortcut_full = QAction(self)
        self.shortcut_full.setShortcut(QKeySequence("F"))
        self.shortcut_full.triggered.connect(self.toggle_fullscreen)
        self.addAction(self.shortcut_full)
        self.shortcut_next = QAction(self)
        self.shortcut_next.setShortcut(QKeySequence("N"))
        self.shortcut_next.triggered.connect(lambda: self.channel_skip(1))
        self.addAction(self.shortcut_next)
        self.shortcut_prev = QAction(self)
        self.shortcut_prev.setShortcut(QKeySequence("P"))
        self.shortcut_prev.triggered.connect(lambda: self.channel_skip(-1))
        self.addAction(self.shortcut_prev)
        self.shortcut_volup = QAction(self)
        self.shortcut_volup.setShortcut(QKeySequence("Up"))
        self.shortcut_volup.triggered.connect(lambda: self.controls.volume_slider.setValue(min(100, self.controls.volume_slider.value()+5)))
        self.addAction(self.shortcut_volup)
        self.shortcut_voldown = QAction(self)
        self.shortcut_voldown.setShortcut(QKeySequence("Down"))
        self.shortcut_voldown.triggered.connect(lambda: self.controls.volume_slider.setValue(max(0, self.controls.volume_slider.value()-5)))
        self.addAction(self.shortcut_voldown)

        # Drag & Drop
        self.setAcceptDrops(True)

        # Si hay último canal, reprodúcelo
        if self.last_channel:
            self.play_media(self.last_channel)

    # Drag & Drop
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path.lower().endswith((".m3u", ".m3u8")):
                self.load_file_from_path(path)

    def load_file_from_path(self, path):
        self.url_entry.setText(path)
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            self.parse_m3u(content)
            self.add_recent(path)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo leer el archivo: {e}")

    def update_recents_menu(self):
        self.recents_menu.clear()
        for entry in self.recents:
            act = QAction(entry, self)
            act.triggered.connect(lambda checked, e=entry: self.load_recent(e))
            self.recents_menu.addAction(act)

    def add_recent(self, entry):
        if entry not in self.recents:
            self.recents.insert(0, entry)
            self.recents = self.recents[:10]
            self.config["recents"] = self.recents
            save_config(self.config)
            self.update_recents_menu()

    def load_recent(self, entry):
        if entry.startswith("http"):
            self.url_entry.setText(entry)
            self.load_url()
        else:
            self.load_file_from_path(entry)

    def set_background_gradient(self):
        palette = QPalette()
        gradient = QLinearGradient(0, 0, 0, self.height())
        gradient.setColorAt(0.0, QColor(PASTEL_BG1))
        gradient.setColorAt(1.0, QColor(PASTEL_BG2))
        palette.setBrush(QPalette.ColorRole.Window, QBrush(gradient))
        self.setPalette(palette)

    def resizeEvent(self, event):
        self.set_background_gradient()
        super().resizeEvent(event)

    def load_url(self):
        url = self.url_entry.text().strip()
        if not url:
            QMessageBox.warning(self, "Advertencia", "Por favor, introduce una URL.")
            return
        try:
            if url.endswith(('.m3u8', '.ts', '.mp4', '.mov', '.avi', '.mkv', '.webm')):
                self.channels_by_category = {"Stream Directo": [{"name": os.path.basename(url), "url": url}]}
                self.update_channel_list()
                self.play_media(url)
                self.add_recent(url)
            else:
                response = requests.get(url, timeout=15)
                response.raise_for_status()
                self.parse_m3u(response.text)
                self.add_recent(url)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo cargar la URL: {e}")

    def load_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Abrir archivo M3U", "", "Archivos M3U (*.m3u *.m3u8);;Todos los archivos (*)")
        if file_path:
            self.load_file_from_path(file_path)

    def load_epg(self):
        epg_path, _ = QFileDialog.getOpenFileName(self, "Cargar archivo EPG XMLTV", "", "Archivos XMLTV (*.xml *.xmltv);;Todos los archivos (*)")
        if epg_path:
            try:
                tree = ET.parse(epg_path)
                root = tree.getroot()
                self.epg_data = {}
                for ch in root.findall("channel"):
                    id_ = ch.attrib.get("id")
                    display_name = ch.findtext("display-name")
                    self.epg_data[id_] = {"name": display_name, "programs": []}
                for prog in root.findall("programme"):
                    ch_id = prog.attrib.get("channel")
                    start = prog.attrib.get("start")
                    stop = prog.attrib.get("stop")
                    title = prog.findtext("title")
                    if ch_id in self.epg_data:
                        self.epg_data[ch_id]["programs"].append({
                            "start": start, "stop": stop, "title": title
                        })
                self.epg_loaded = True
                QMessageBox.information(self, "EPG", "EPG cargado correctamente.")
            except Exception as e:
                QMessageBox.critical(self, "EPG", f"Error al cargar EPG: {e}")

    def parse_m3u(self, content):
        self.channels_by_category = {"Sin Categoría": []}
        lines = content.splitlines()
        current_name = "Unknown Channel"
        current_group = "Sin Categoría"
        current_logo = ""
        current_tvgid = ""
        self.channel_items = []
        for line in lines:
            line = line.strip()
            if line.startswith("#EXTINF:"):
                name_match = re.search(r'#EXTINF:.*,(.+)', line)
                if name_match:
                    current_name = name_match.group(1).strip()
                else:
                    current_name = "Unknown Channel"
                group_match = re.search(r'group-title="([^"]+)"', line)
                if group_match:
                    current_group = group_match.group(1).strip()
                else:
                    current_group = "Sin Categoría"
                logo_match = re.search(r'tvg-logo="([^"]+)"', line)
                if logo_match:
                    current_logo = logo_match.group(1)
                else:
                    current_logo = ""
                tvgid_match = re.search(r'tvg-id="([^"]+)"', line)
                if tvgid_match:
                    current_tvgid = tvgid_match.group(1)
                else:
                    current_tvgid = ""
                if current_group not in self.channels_by_category:
                    self.channels_by_category[current_group] = []
            elif line.startswith("http") or line.startswith("https://"):
                if current_name != "Unknown Channel":
                    ch = {"name": current_name, "url": line, "logo": current_logo, "tvgid": current_tvgid}
                    self.channels_by_category[current_group].append(ch)
                    self.channel_items.append(ch)
                current_name = "Unknown Channel"
                current_group = "Sin Categoría"
                current_logo = ""
                current_tvgid = ""
        self.update_channel_list()

    def update_channel_list(self):
        self.channel_list.clear()
        self.fav_list.clear()
        for category, channels in self.channels_by_category.items():
            if channels:
                category_item = QListWidgetItem(f"--- {category} ---")
                category_item.setFlags(Qt.ItemFlag.NoItemFlags)
                self.channel_list.addItem(category_item)
                for channel in channels:
                    item = self.channel_item_widget(channel)
                    self.channel_list.addItem(item)
        # Favoritos
        for ch in self.channel_items:
            if ch["url"] in self.favorites:
                item = self.channel_item_widget(ch, favorite=True)
                self.fav_list.addItem(item)

    def channel_item_widget(self, channel, favorite=False):
        name = channel["name"]
        url = channel["url"]
        logo = channel.get("logo", "")
        item = QListWidgetItem()
        text = name
        if favorite or url in self.favorites:
            text = "⭐ " + text
        item.setText(text)
        item.setData(Qt.ItemDataRole.UserRole, url)
        # Miniatura/logo
        if logo:
            try:
                # SOLO CARGA LOGOS LOCALES, NO REMOTOS
                if not logo.startswith("http"):
                    pixmap = QPixmap(logo)
                    if not pixmap.isNull():
                        item.setIcon(QIcon(pixmap.scaled(32, 32, Qt.AspectRatioMode.KeepAspectRatio)))
            # Si quieres logos remotos, usa threads o QNetworkAccessManager
            except Exception:
                pass
        return item

    def on_channel_select(self, item):
        url = item.data(Qt.ItemDataRole.UserRole)
        if url:
            self.current_index = self.find_channel_index(url)
            self.play_media(url)
            self.last_channel = url
            self.config["last_channel"] = url
            save_config(self.config)

    def on_fav_select(self, item):
        url = item.data(Qt.ItemDataRole.UserRole)
        if url:
            self.current_index = self.find_channel_index(url)
            self.play_media(url)
            self.last_channel = url
            self.config["last_channel"] = url
            save_config(self.config)

    def find_channel_index(self, url):
        for idx, ch in enumerate(self.channel_items):
            if ch["url"] == url:
                return idx
        return -1

    def play_media(self, media_url, pos=0, volume=None):
        if self.player.is_playing():
            self.player.stop()
        media = self.vlc_instance.media_new(media_url)
        self.player.set_media(media)
        if sys.platform.startswith("linux"):
            self.player.set_xwindow(self.video_frame.winId())
        elif sys.platform == "win32":
            self.player.set_hwnd(int(self.video_frame.winId()))
        elif sys.platform == "darwin":
            self.player.set_nsobject(int(self.video_frame.winId()))
        self.player.play()
        self.current_channel_url = media_url
        self.video_frame.setText("Cargando video...")
        if pos > 0:
            QTimer.singleShot(500, lambda: self.player.set_time(pos))
        if volume is not None:
            self.set_volume(volume)
        # Subtítulos y pistas de audio
        QTimer.singleShot(1000, self.show_tracks)

    def show_tracks(self):
        # Subtítulos
        tracks = self.player.video_get_spu_description()
        if tracks and len(tracks) > 1:
            menu = QMenu("Subtítulos", self)
            for idx, (track_id, name) in enumerate(tracks):
                act = QAction(name, self)
                act.setCheckable(True)
                act.setChecked(self.player.video_get_spu() == track_id)
                act.triggered.connect(lambda checked, tid=track_id: self.player.video_set_spu(tid))
                menu.addAction(act)
            menu.popup(self.mapToGlobal(self.video_frame.pos()))
        # Pistas de audio
        audios = self.player.audio_get_track_description()
        if audios and len(audios) > 1:
            menu = QMenu("Audio", self)
            for idx, (track_id, name) in enumerate(audios):
                act = QAction(name, self)
                act.setCheckable(True)
                act.setChecked(self.player.audio_get_track() == track_id)
                act.triggered.connect(lambda checked, tid=track_id: self.player.audio_set_track(tid))
                menu.addAction(act)
            menu.popup(self.mapToGlobal(self.video_frame.pos()))

    def contextMenuEvent(self, event):
        # Favoritos desde menú contextual
        item = self.channel_list.itemAt(self.channel_list.mapFrom(self, event.pos()))
        if item and item.data(Qt.ItemDataRole.UserRole):
            url = item.data(Qt.ItemDataRole.UserRole)
            menu = QMenu(self)
            if url in self.favorites:
                act = QAction("Quitar de Favoritos", self)
                act.triggered.connect(lambda: self.toggle_favorite(url, False))
            else:
                act = QAction("Agregar a Favoritos", self)
                act.triggered.connect(lambda: self.toggle_favorite(url, True))
            menu.addAction(act)
            menu.exec(event.globalPos())

    def toggle_favorite(self, url, add=True):
        if add:
            self.favorites.add(url)
        else:
            self.favorites.discard(url)
        self.config["favorites"] = list(self.favorites)
        save_config(self.config)
        self.update_channel_list()

    def filter_channels(self, text):
        text = text.lower()
        self.channel_list.clear()
        for category, channels in self.channels_by_category.items():
            filtered = [c for c in channels if text in c["name"].lower()]
            if filtered:
                category_item = QListWidgetItem(f"--- {category} ---")
                category_item.setFlags(Qt.ItemFlag.NoItemFlags)
                self.channel_list.addItem(category_item)
                for channel in filtered:
                    item = self.channel_item_widget(channel)
                    self.channel_list.addItem(item)

    def set_volume(self, value):
        self.player.audio_set_volume(value)
        self.last_volume = value
        self.config["last_volume"] = value
        save_config(self.config)

    def seek_position(self, value):
        length = self.player.get_length()
        if length > 0:
            self.player.set_time(int(length * value / 1000))

    def skip(self, seconds):
        cur = self.player.get_time()
        self.player.set_time(cur + seconds * 1000)

    def update_slider(self):
        length = self.player.get_length()
        if length > 0:
            pos = self.player.get_time() / length
            self.controls.slider.blockSignals(True)
            self.controls.slider.setValue(int(pos * 1000))
            self.controls.slider.blockSignals(False)
        else:
            self.controls.slider.setValue(0)

    def channel_skip(self, direction):
        if not self.channel_items:
            return
        if self.current_index == -1:
            self.current_index = 0
        else:
            self.current_index = (self.current_index + direction) % len(self.channel_items)
        channel = self.channel_items[self.current_index]
        self.play_media(channel["url"])

    def toggle_fullscreen(self):
        if not self.is_fullscreen:
            self.showFullScreen()
            self.is_fullscreen = True
            self.max_btn.setText("Salir Pantalla Completa")
        else:
            self.showNormal()
            self.is_fullscreen = False
            self.max_btn.setText("Pantalla Completa")

    def open_pip(self):
        if self.current_channel_url:
            self.stop()
            if self.pip_window is None or not self.pip_window.isVisible():
                pos = self.player.get_time()
                vol = self.controls.volume_slider.value()
                self.pip_window = PiPWindow(
                    self.current_channel_url,
                    self.pip_controls_callback,
                    self.channel_items,
                    self.current_index,
                    volume=vol
                )
                self.pip_window.closed.connect(self.on_pip_closed)
                self.pip_window.show()
            else:
                self.pip_window.activateWindow()
        else:
            QMessageBox.information(self, "PiP", "Primero selecciona y reproduce un canal.")

    def on_pip_closed(self, url, pos, vol):
        self.pip_window = None
        self.play_media(url, pos, vol)

    def pip_controls_callback(self, action, pip_window):
        if action == "prev":
            pip_window.current_index = (pip_window.current_index - 1) % len(pip_window.channel_list)
        elif action == "next":
            pip_window.current_index = (pip_window.current_index + 1) % len(pip_window.channel_list)
        channel = pip_window.channel_list[pip_window.current_index]
        pip_window.media_url = channel["url"]
        pip_window.play_media(channel["url"])

    def stop(self):
        self.player.stop()
        self.video_frame.setText("Aquí se mostrará el video")
    
    def toggle_play_pause(self):
        if self.player.is_playing():
            self.player.pause()
        else:
            self.player.play()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    player = IPTVPlayer()
    player.show()
    sys.exit(app.exec())