# -*- coding: utf-8 -*-
import sys
import subprocess
import importlib

# Lista completa de módulos requeridos
REQUIRED_MODULES = [
    "requests", "PyQt6", "python-vlc", "pychromecast", "zeroconf"
]

for module in REQUIRED_MODULES:
    try:
        importlib.import_module(module)
    except ImportError:
        print(f"Instalando módulo requerido: {module} ...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", module])

import importlib
import pychromecast
import os
import subprocess
import re
import requests
import vlc
import json
import logging
import time
from pychromecast import CastBrowser, SimpleCastListener
import zeroconf
from pychromecast import Chromecast
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QMessageBox, QScrollArea, QCheckBox, QGroupBox, QListWidget,
    QTabWidget, QDialog, QTextEdit, QListWidgetItem, QFileDialog, QFrame,
    QSlider, QStyle, QMenu, QProgressBar, QGraphicsOpacityEffect, QTreeWidget, QTreeWidgetItem, QSizePolicy,
    QInputDialog
)
from PyQt6.QtGui import QIcon, QAction, QKeySequence, QCursor, QFont
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer, QPropertyAnimation, QEasingCurve, QSize
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib

TRUSTED_DEVICES_FILE = "trusted_cast_devices.json"

def load_trusted_devices():
    if os.path.exists(TRUSTED_DEVICES_FILE):
        with open(TRUSTED_DEVICES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def save_trusted_devices(devices):
    with open(TRUSTED_DEVICES_FILE, "w", encoding="utf-8") as f:
        json.dump(devices, f, indent=2)

def ensure_dependencies():
    required_modules = ['pychromecast', 'zeroconf']
    for module in required_modules:
        try:
            importlib.import_module(module)
            logger.info(f"Módulo {module} ya está instalado")
        except ImportError:
            logger.warning(f"Módulo {module} no encontrado, instalando...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", module])
                logger.info(f"Módulo {module} instalado correctamente")
            except subprocess.CalledProcessError as e:
                logger.error(f"Error al instalar {module}: {e}")
                raise SystemExit(f"Error: No se pudo instalar {module}. Por favor, instálalo manualmente con 'pip install {module}'")

# Configurar logging
logging.basicConfig(
    level=logging.INFO,  # Cambia de DEBUG a INFO para reducir mensajes en consola
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# --- Singleton para VLC Instance ---
class VLCInstance:
    _instance = None
    def __new__(cls):
        if cls._instance is None:
            cls._instance = vlc.Instance()
            if cls._instance is None:
                raise RuntimeError("No se pudo crear la instancia de VLC.")
        return cls._instance
    @classmethod
    def release(cls):
        if cls._instance:
            cls._instance.release()
            cls._instance = None

# --- Archivo de configuración para favoritos y caché ---
CONFIG_FILE = "iptv_config.json"
CACHE_DIR = "m3u_cache"
CACHE_TIMEOUT = 24 * 60 * 60  # 24 horas en segundos

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

# --- Verificación e instalación de módulos requeridos ---
def module_installed(module_name):
    try:
        __import__(module_name)
        return True
    except ImportError:
        return False

def check_modules_cache():
    cfg = load_config()
    cached = cfg.get("modules_installed", {})
    return cached.get("state", False)

def save_modules_cache():
    cfg = load_config()
    cfg["modules_installed"] = {"state": True, "timestamp": time.time()}
    save_config(cfg)

REQUIRED = ["requests", "PyQt6", "vlc", "pychromecast"]
if not check_modules_cache():
    for pkg in REQUIRED:
        if not module_installed(pkg):
            logger.error(f"Módulo {pkg} no encontrado. Instalando...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", pkg])
            except subprocess.CalledProcessError as e:
                logger.error(f"Error al instalar {pkg}: {e}")
                print(f"No se pudo instalar {pkg}. Por favor, instálalo manualmente con: pip install {pkg}")
                sys.exit(1)
    save_modules_cache()

# --- Configuración de VLC ---
vlc_path = r"C:\Program Files\VideoLAN\VLC"
if not os.path.exists(vlc_path):
    vlc_path_alternative = r"C:\Program Files (x86)\VideoLAN\VLC"
    if os.path.exists(vlc_path_alternative):
        vlc_path = vlc_path_alternative
    else:
        logger.error(f"La ruta de VLC ({vlc_path}) no existe. Instala VLC desde https://www.videolan.org/vlc/.")
        print(f"No se encontró VLC en {vlc_path} ni en {vlc_path_alternative}.")
        print("Instala VLC desde https://www.videolan.org/vlc/ y asegúrate de que la arquitectura (32-bit o 64-bit) coincida con Python.")
        sys.exit(1)
os.environ["PATH"] = vlc_path + os.pathsep + os.environ["PATH"]

# --- Verificación de la versión de VLC ---
def check_vlc_version():
    try:
        instance = VLCInstance()
        version = vlc.libvlc_get_version()
        logger.info(f"VLC Version: {version}")
        return True
    except Exception as e:
        logger.error(f"Error al verificar la versión de VLC: {e}")
        return False

# --- Función para generar hash de URL para caché ---
def get_cache_filename(url):
    return os.path.join(CACHE_DIR, f"{hashlib.md5(url.encode()).hexdigest()}.m3u")

# --- Cargar estilo desde archivo externo ---
def load_stylesheet():
    try:
        style_path = os.path.join(os.path.dirname(__file__), "style.qss")
        with open(style_path, "r", encoding="utf-8") as f:
            stylesheet = f.read()
            if not stylesheet.strip():
                logger.error("El archivo style.qss está vacío.")
                return """
                    QWidget {
                        background: #1e2a38;
                        color: #e0e7ff;
                        font-family: 'Segoe UI', Arial, sans-serif;
                    }
                    QTabWidget::pane {
                        border: 1px solid #3b4a5a;
                        border-radius: 8px;
                        background: #263548;
                    }
                    QTabBar::tab {
                        background: #1e2a38;
                        color: #e0e7ff;
                        padding: 10px 20px;
                        margin-right: 2px;
                        border-top-left-radius: 8px;
                        border-top-right-radius: 8px;
                    }
                    QTabBar::tab:selected {
                        background: #0288d1;
                        color: #ffffff;
                    }
                    QPushButton {
                        background: #0288d1;
                        color: #ffffff;
                        border: none;
                        border-radius: 8px;
                        padding: 8px 16px;
                        font-size: 14px;
                    }
                    QPushButton:hover {
                        background: #039be5;
                    }
                    QPushButton:pressed {
                        background: #0277bd;
                    }
                    QLineEdit {
                        background: #2e3b4e;
                        color: #e0e7ff;
                        border: 1px solid #3b4a5a;
                        border-radius: 6px;
                        padding: 6px;
                    }
                    QListWidget, QTreeWidget {
                        background: #2e3b4e;
                        color: #e0e7ff;
                        border: 1px solid #3b4a5a;
                        border-radius: 6px;
                    }
                    QScrollArea {
                        background: #2e3b4e;
                        border: 1px solid #3b4a5a;
                        border-radius: 6px;
                    }
                    QCheckBox {
                        color: #e0e7ff;
                    }
                    QProgressBar {
                        background: #2e3b4e;
                        border: 1px solid #3b4a5a;
                        border-radius: 6px;
                        text-align: center;
                        color: #e0e7ff;
                    }
                    QProgressBar::chunk {
                        background: #0288d1;
                        border-radius: 4px;
                    }
                    QSlider::groove:horizontal {
                        height: 8px;
                        background: #2e3b4e;
                        border-radius: 4px;
                    }
                    QSlider::handle:horizontal {
                        background: #0288d1;
                        width: 16px;
                        height: 16px;
                        border-radius: 8px;
                        margin: -4px 0;
                    }
                """
            return stylesheet
    except FileNotFoundError:
        logger.error(f"No se encontró el archivo style.qss en {style_path}")
        return """
            QWidget {
                background: #1e2a38;
                color: #e0e7ff;
                font-family: 'Segoe UI', Arial, sans-serif;
            }
            QTabWidget::pane {
                border: 1px solid #3b4a5a;
                border-radius: 8px;
                background: #263548;
            }
            QTabBar::tab {
                background: #1e2a38;
                color: #e0e7ff;
                padding: 10px 20px;
                margin-right: 2px;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
            }
            QTabBar::tab:selected {
                background: #0288d1;
                color: #ffffff;
            }
            QPushButton {
                background: #0288d1;
                color: #ffffff;
                border: none;
                border-radius: 8px;
                padding: 8px 16px;
                font-size: 14px;
            }
            QPushButton:hover {
                background: #039be5;
            }
            QPushButton:pressed {
                background: #0277bd;
            }
            QLineEdit {
                background: #2e3b4e;
                color: #e0e7ff;
                border: 1px solid #3b4a5a;
                border-radius: 6px;
                padding: 6px;
            }
            QListWidget, QTreeWidget {
                background: #2e3b4e;
                color: #e0e7ff;
                border: 1px solid #3b4a5a;
                border-radius: 6px;
            }
            QScrollArea {
                background: #2e3b4e;
                border: 1px solid #3b4a5a;
                border-radius: 6px;
            }
            QCheckBox {
                color: #e0e7ff;
            }
            QProgressBar {
                background: #2e3b4e;
                border: 1px solid #3b4a5a;
                border-radius: 6px;
                text-align: center;
                color: #e0e7ff;
            }
            QProgressBar::chunk {
                background: #0288d1;
                border-radius: 4px;
            }
            QSlider::groove:horizontal {
                height: 8px;
                background: #2e3b4e;
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                background: #0288d1;
                width: 16px;
                height: 16px;
                border-radius: 8px;
                margin: -4px 0;
            }
        """
    except Exception as e:
        logger.error(f"Error al leer style.qss: {e}")
        return """
            QWidget {
                background: #1e2a38;
                color: #e0e7ff;
                font-family: 'Segoe UI', Arial, sans-serif;
            }
            QTabWidget::pane {
                border: 1px solid #3b4a5a;
                border-radius: 8px;
                background: #263548;
            }
            QTabBar::tab {
                background: #1e2a38;
                color: #e0e7ff;
                padding: 10px 20px;
                margin-right: 2px;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
            }
            QTabBar::tab:selected {
                background: #0288d1;
                color: #ffffff;
            }
            QPushButton {
                background: #0288d1;
                color: #ffffff;
                border: none;
                border-radius: 8px;
                padding: 8px 16px;
                font-size: 14px;
            }
            QPushButton:hover {
                background: #039be5;
            }
            QPushButton:pressed {
                background: #0277bd;
            }
            QLineEdit {
                background: #2e3b4e;
                color: #e0e7ff;
                border: 1px solid #3b4a5a;
                border-radius: 6px;
                padding: 6px;
            }
            QListWidget, QTreeWidget {
                background: #2e3b4e;
                color: #e0e7ff;
                border: 1px solid #3b4a5a;
                border-radius: 6px;
            }
            QScrollArea {
                background: #2e3b4e;
                border: 1px solid #3b4a5a;
                border-radius: 6px;
            }
            QCheckBox {
                color: #e0e7ff;
            }
            QProgressBar {
                background: #2e3b4e;
                border: 1px solid #3b4a5a;
                border-radius: 6px;
                text-align: center;
                color: #e0e7ff;
            }
            QProgressBar::chunk {
                background: #0288d1;
                border-radius: 4px;
            }
            QSlider::groove:horizontal {
                height: 8px;
                background: #2e3b4e;
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                background: #0288d1;
                width: 16px;
                height: 16px;
                border-radius: 8px;
                margin: -4px 0;
            }
        """

# --- Clase para controles de reproducción ---
class PlayerControls(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background-color: rgba(33, 44, 55, 0.9); border-radius: 12px;")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)
        self.prev_btn = QPushButton(objectName="playback_prev_btn")
        self.prev_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "skip_previous.svg")))
        self.rew_btn = QPushButton(objectName="playback_rew_btn")
        self.rew_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "fast_rewind.svg")))
        self.play_btn = QPushButton(objectName="playback_play_btn")
        self.play_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "play_arrow.svg")))
        self.stop_btn = QPushButton(objectName="playback_stop_btn")
        self.stop_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "stop.svg")))
        self.fwd_btn = QPushButton(objectName="playback_fwd_btn")
        self.fwd_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "fast_forward.svg")))
        self.next_btn = QPushButton(objectName="playback_next_btn")
        self.next_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "skip_next.svg")))
        self.pip_btn = QPushButton(objectName="playback_pip_btn")
        self.pip_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "picture_in_picture.svg")))
        self.cast_btn = QPushButton(objectName="playback_cast_btn")
        self.cast_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "cast.svg")))
        self.fullscreen_btn = QPushButton(objectName="playback_fullscreen_btn")
        self.fullscreen_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "fullscreen.svg")))
        for btn in [self.prev_btn, self.rew_btn, self.play_btn, self.stop_btn, self.fwd_btn, self.next_btn, self.pip_btn, self.cast_btn, self.fullscreen_btn]:
            btn.setFixedSize(44, 44)
            btn.setIconSize(QSize(28, 28))
            btn.setStyleSheet("QPushButton { }")
            layout.addWidget(btn)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 1000)
        self.slider.setStyleSheet("""
            QSlider::groove:horizontal {
                height: 8px;
                background: #2e3b4e;
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                background: #0288d1;
                width: 16px;
                height: 16px;
                border-radius: 8px;
                margin: -4px 0;
            }
        """)
        self.time_label = QLabel("00:00 / 00:00")
        self.time_label.setStyleSheet("color: #e0e7ff; font-size: 13px; background: transparent; font-family: 'Segoe UI';")
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(80)
        self.volume_slider.setFixedWidth(120)
        self.volume_slider.setToolTip("Volumen")
        self.volume_slider.setStyleSheet("""
            QSlider::groove:horizontal {
                height: 8px;
                background: #2e3b4e;
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                background: #0288d1;
                width: 16px;
                height: 16px;
                border-radius: 8px;
                margin: -4px 0;
            }
        """)
        layout.addWidget(self.slider)
        layout.addWidget(self.time_label)
        layout.addWidget(QLabel("🔊", styleSheet="color: #e0e7ff; background: transparent;"))
        layout.addWidget(self.volume_slider)
        self.setLayout(layout)
        self.opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.opacity_effect)
        self.opacity_effect.setOpacity(1.0)
        self.opacity_animation = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.opacity_animation.setDuration(500)
        self.opacity_animation.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self.setVisible(True)

    def show_with_animation(self):
        if not self.isVisible():
            self.setVisible(True)
        self.opacity_animation.stop()
        self.opacity_animation.setStartValue(self.opacity_effect.opacity())
        self.opacity_animation.setEndValue(1.0)
        self.opacity_animation.start()

    #def hide_with_animation(self):
        #self.opacity_animation.stop()
        #self.opacity_animation.setStartValue(self.opacity_effect.opacity())
        #self.opacity_animation.setEndValue(0.0)
        #self.opacity_animation.finished.connect(lambda: self.setVisible(False) if self.opacity_animation.state() == QPropertyAnimation.State.Stopped else None)
        #self.opacity_animation.start()

# --- Clase para ventana PiP ---
class PiPWindow(QWidget):
    closed = pyqtSignal(str, int, int)
    def __init__(self, media_url, controls_callback, channel_list, current_index, volume=80):
        super().__init__()
        self.setWindowTitle("PiP - IPTV")
        self.setGeometry(100, 100, 400, 225)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.vlc_instance = None
        self.player = None
        try:
            self.vlc_instance = VLCInstance()
            self.player = self.vlc_instance.media_player_new()
        except Exception as e:
            logger.error(f"Error al inicializar VLC en PiPWindow: {e}")
            print(f"No se pudo inicializar VLC en PiPWindow:\n{e}")
            print("Asegúrate de que VLC esté instalado y sea compatible con Python.")
            self.player = None
        self.video_frame = QFrame()
        self.video_frame.setStyleSheet("background-color: black; border-radius: 8px;")
        self.controls = PlayerControls(self)
        self.controls.setMaximumHeight(60)
        self.controls.setMinimumHeight(60)
        self.controls.setVisible(True)
        self.channel_list = channel_list
        self.current_index = current_index
        self.media_url = media_url
        self.controls_callback = controls_callback
        video_layout = QVBoxLayout()
        video_layout.setContentsMargins(4, 4, 4, 4)
        video_layout.setSpacing(4)
        video_layout.addWidget(self.video_frame)
        video_layout.addWidget(self.controls)
        self.setLayout(video_layout)
        if self.player:
            self.play_media(media_url)
        self.controls.play_btn.clicked.connect(self.toggle_play_pause)
        self.controls.stop_btn.clicked.connect(self.stop)
        self.controls.slider.sliderMoved.connect(self.seek_position)
        self.controls.prev_btn.clicked.connect(lambda: controls_callback("prev", self))
        self.controls.next_btn.clicked.connect(lambda: controls_callback("next", self))
        self.controls.rew_btn.clicked.connect(lambda: self.skip(-10))
        self.controls.fwd_btn.clicked.connect(lambda: self.skip(10))
        self.controls.volume_slider.valueChanged.connect(self.set_volume)
        self.controls.volume_slider.setValue(volume)
        self.set_volume(volume)
        self.slider_timer = QTimer(self)
        self.slider_timer.timeout.connect(self.update_slider)
        self.slider_timer.start(500)
        self.setMouseTracking(True)

    def play_media(self, media_url):
        if not self.player:
            return
        try:
            if self.player.is_playing():
                self.player.stop()
            self._media = self.vlc_instance.media_new(media_url)
            self.player.set_media(self._media)
            if sys.platform == "win32":
                self.player.set_hwnd(self.video_frame.winId())
            elif sys.platform.startswith("linux"):
                self.player.set_xwindow(self.video_frame.winId())
            elif sys.platform == "darwin":
                self.player.set_nsobject(int(self.video_frame.winId()))
            self.player.play()
            QTimer.singleShot(1000, self.show_tracks)
        except Exception as e:
            logger.error(f"Error al reproducir en PiPWindow: {e}")
            QMessageBox.critical(self, "Error", f"No se pudo reproducir el canal:\n{e}")

    def toggle_play_pause(self):
        if self.player and self.player.is_playing():
            self.player.pause()
            self.controls.play_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "play_arrow.svg")))
        elif self.player:
            self.player.play()
            self.controls.play_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "pause.svg")))

    def stop(self):
        if self.player:
            self.player.stop()
            self.controls.play_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "play_arrow.svg")))

    def seek_position(self, value):
        if self.player:
            length = self.player.get_length()
            if length > 0:
                self.player.set_time(int(length * value / 1000))

    def skip(self, seconds):
        if self.player:
            self.player.set_time(self.player.get_time() + seconds * 1000)

    def update_slider(self):
        if not self.player:
            return
        length = self.player.get_length()
        if length > 0:
            pos = self.player.get_time() / length
            self.controls.slider.blockSignals(True)
            self.controls.slider.setValue(int(pos * 1000))
            self.controls.slider.blockSignals(False)
            current_time = self.player.get_time() // 1000
            total_time = length // 1000
            self.controls.time_label.setText(f"{current_time//60:02d}:{current_time%60:02d} / {total_time//60:02d}:{total_time%60:02d}")
        else:
            self.controls.slider.setValue(0)
            self.controls.time_label.setText("00:00 / 00:00")

    def set_volume(self, value):
        if self.player:
            self.player.audio_set_volume(value)

    def show_tracks(self):
        if not self.player:
            return
        try:
            tracks = self.player.video_get_spu_description()
            if tracks and len(tracks) > 1:
                menu = QMenu("Subtítulos", self)
                for idx, (track_id, name) in enumerate(tracks):
                    act = QAction(name, self)
                    act.setCheckable(True)
                    act.setChecked(self.player.video_get_spu() == track_id)
                    act.triggered.connect(lambda checked, tid=track_id: self.player.video_set_spu(tid))
                    menu.addAction(act)
                menu.popup(self.mapToGlobal(self.pos()))
            audios = self.player.audio_get_track_description()
            if audios and len(audios) > 1:
                menu = QMenu("Audio", self)
                for idx, (track_id, name) in enumerate(audios):
                    act = QAction(name, self)
                    act.setCheckable(True)
                    act.setChecked(self.player.audio_get_track() == track_id)
                    act.triggered.connect(lambda checked, tid=track_id: self.player.audio_set_track(tid))
                    menu.addAction(act)
                menu.popup(self.mapToGlobal(self.pos()))
        except Exception as e:
            logger.error(f"No se pudieron cargar subtítulos/audio: {e}")
            QMessageBox.critical(self, "Error", f"No se pudieron cargar subtítulos/audio:\n{e}")

    def closeEvent(self, event):
        try:
            self.slider_timer.stop()
            url = self.media_url
            pos = self.player.get_time() if self.player else 0
            vol = self.controls.volume_slider.value()
            if self.player:
                self.player.stop()
                self.player.release()
                self.player = None
            self.closed.emit(url, pos, vol)
            event.accept()
        except Exception as e:
            logger.error(f"Error al cerrar PiPWindow: {e}")
            event.accept()

# --- Clase para diálogo de Chromecast mejorado ---
class ChromecastDiscoveryThread(QThread):
    discovered = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.devices = []

    def run(self):
        zc = None
        browser = None
        try:
            logger.info("Iniciando escaneo de dispositivos Chromecast con CastBrowser")
            self.devices = []
            listener = SimpleCastListener(
                add_callback=self.add_device,
                remove_callback=self.remove_device,
                update_callback=self.update_device
            )
            zc = zeroconf.Zeroconf()
            browser = CastBrowser(listener, zc)
            browser.start_discovery()
            
            # Aumentar el tiempo de escaneo a 20 segundos para dar más tiempo a dispositivos lentos
            QThread.sleep(20)  # Escaneo de 20 segundos
            
            # Asegurarse de detener el descubrimiento correctamente
            if browser:
                browser.stop_discovery()
            
            # Cerrar zeroconf de manera segura
            if zc:
                zc.close()
                
            if not self.devices:
                logger.warning("No se encontraron dispositivos Chromecast en la red")
            self.discovered.emit(self.devices)
        except Exception as e:
            logger.error(f"Error en descubrimiento: {e}")
            self.error.emit(str(e))
        finally:
            # Asegurarse de que los recursos se liberen correctamente
            try:
                if browser:
                    browser.stop_discovery()
            except Exception as e:
                logger.error(f"Error al detener el descubrimiento: {e}")
                
            try:
                if zc:
                    zc.close()
            except Exception as e:
                logger.error(f"Error al cerrar zeroconf: {e}")

    def add_device(self, uuid, service):
        try:
            zc = zeroconf.Zeroconf()
            # Aumentar el timeout a 10000ms (10 segundos) para dar más tiempo a dispositivos lentos
            info = zc.get_service_info('_googlecast._tcp.local.', service, timeout=10000)
            
            # Si no se pudo obtener información, intentar extraer datos básicos del nombre del servicio
            if not info:
                logger.warning(f"No se pudo obtener info para {service}")
                
                # Intentar extraer información básica del nombre del servicio
                # Ejemplo: X88MiNi13TV.8800.F10-d13c213126d08eb31ad0b61972e8de34._googlecast._tcp.local.
                try:
                    # Extraer el nombre del dispositivo de la primera parte del servicio
                    parts = service.split('.')
                    device_name = parts[0]
                    
                    # Intentar extraer la IP si está disponible en el nombre del servicio
                    # Algunos dispositivos incluyen la IP en el formato nombre.IP.identificador
                    ip_address = 'Unknown'
                    if len(parts) > 1 and parts[1].replace('.', '').isdigit():
                        ip_segments = []
                        for i in range(1, min(5, len(parts))):
                            if parts[i].replace('.', '').isdigit() and len(parts[i]) <= 3:
                                ip_segments.append(parts[i])
                            else:
                                break
                        if len(ip_segments) == 4:
                            ip_address = '.'.join(ip_segments)
                    
                    # Crear información básica del dispositivo
                    device_info = {
                        'uuid': str(uuid),
                        'friendly_name': device_name,
                        'model_name': 'Android TV',  # Asumimos que es Android TV si no hay info
                        'host': ip_address,
                        'port': 8009  # Puerto por defecto para Chromecast/Android TV
                    }
                    
                    self.devices.append(device_info)
                    logger.info(f"Dispositivo encontrado (info parcial): {device_info['friendly_name']} ({device_info['host']}:{device_info['port']})")
                except Exception as parse_error:
                    logger.error(f"Error al analizar nombre de servicio {service}: {parse_error}")
                
                zc.close()
                return
                
            # Procesamiento normal si se obtuvo información completa
            ip_address = info.parsed_addresses()[0] if info.addresses else 'Unknown'
            properties = {k.decode('utf-8'): v.decode('utf-8') if isinstance(v, bytes) else v for k, v in (info.properties.items() if info.properties else {})}
            device_info = {
                'uuid': str(uuid),
                'friendly_name': properties.get('fn', 'Unknown'),
                'model_name': properties.get('md', 'Unknown'),
                'host': ip_address,
                'port': info.port if info.port else 8009
            }
            self.devices.append(device_info)
            logger.info(f"Dispositivo encontrado: {device_info['friendly_name']} ({device_info['host']}:{device_info['port']})")
            zc.close()
        except Exception as e:
            logger.error(f"Error al conectar con {service}: {e}")
            try:
                zc.close()
            except:
                pass

    def remove_device(self, uuid, service):
        self.devices[:] = [d for d in self.devices if d['uuid'] != str(uuid)]
        logger.info(f"Dispositivo eliminado: {service}")

    def update_device(self, uuid, service):
        try:
            # Primero intentamos encontrar el dispositivo en nuestra lista
            device_index = next((i for i, d in enumerate(self.devices) if d['uuid'] == str(uuid)), None)
            
            # Si encontramos el dispositivo, lo actualizamos
            if device_index is not None:
                # Guardamos la información anterior por si falla la actualización
                old_device_info = self.devices[device_index].copy()
                
                # Intentamos actualizar el dispositivo
                try:
                    self.remove_device(uuid, service)
                    self.add_device(uuid, service)
                except Exception as e:
                    # Si falla la actualización, restauramos la información anterior
                    logger.warning(f"Error al actualizar dispositivo {service}, manteniendo información anterior: {e}")
                    if device_index < len(self.devices):
                        self.devices[device_index] = old_device_info
                    else:
                        self.devices.append(old_device_info)
            else:
                # Si no encontramos el dispositivo, simplemente lo añadimos
                self.add_device(uuid, service)
        except Exception as e:
            logger.error(f"Error en update_device para {service}: {e}")
            # Intentamos añadir el dispositivo como último recurso
            try:
                self.add_device(uuid, service)
            except:
                pass

class DeviceDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Seleccionar Chromecast o Android TV")
        self.setMinimumWidth(400)
        self.chromecasts = []
        self.current_casts = []
        self.init_ui()

    def init_ui(self):
        self.layout = QVBoxLayout(self)
        self.layout.setSpacing(8)
        self.label = QLabel("Buscando dispositivos en la red...")
        self.label.setFont(QFont("Segoe UI", 12))
        self.list = QListWidget()
        self.list.setStyleSheet("border-radius: 6px;")
        self.list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        self.list.itemSelectionChanged.connect(self.enable_ok)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.refresh_btn = QPushButton("🔄 Refrescar")
        self.play_pause_btn = QPushButton("⏯ Reanudar/Pausar")
        self.play_pause_btn.setEnabled(False)
        self.stop_btn = QPushButton("⏹ Detener")
        self.stop_btn.setEnabled(False)
        self.ok_btn = QPushButton("Conectar")
        self.ok_btn.setEnabled(False)
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(50)
        self.volume_slider.setToolTip("Volumen global")
        self.volume_slider.setEnabled(False)
        self.volume_slider.valueChanged.connect(self.set_cast_volume)
        btn_layout = QHBoxLayout()
        btn_layout.addWidget(self.refresh_btn)
        btn_layout.addWidget(self.play_pause_btn)
        btn_layout.addWidget(self.stop_btn)
        btn_layout.addWidget(self.ok_btn)
        self.layout.addWidget(self.label)
        self.layout.addWidget(self.progress)
        self.layout.addWidget(self.list)
        self.layout.addWidget(QLabel("Volumen global:", font=QFont("Segoe UI", 12)))
        self.layout.addWidget(self.volume_slider)
        self.layout.addLayout(btn_layout)
        self.refresh_btn.clicked.connect(self.refresh)
        self.play_pause_btn.clicked.connect(self.toggle_play_pause_cast)
        self.stop_btn.clicked.connect(self.stop_cast)
        self.ok_btn.clicked.connect(self.accept)
        self.refresh()

    def refresh(self):
        self.label.setText("Buscando dispositivos en la red...")
        self.progress.setVisible(True)
        self.list.clear()
        self.thread = ChromecastDiscoveryThread()
        self.thread.discovered.connect(self.on_discovery_finished)
        self.thread.error.connect(self.on_discovery_error)
        self.thread.start()

    def on_discovery_finished(self, chromecasts):
        self.chromecasts = chromecasts
        self.progress.setVisible(False)
        if not chromecasts:
            self.label.setText("No se encontraron dispositivos. Verifica tu red.")
            logger.warning("No se encontraron dispositivos Chromecast")
            QMessageBox.warning(self, "Advertencia", "No se encontraron dispositivos Chromecast en la red.")
        else:
            self.label.setText("Selecciona uno o más dispositivos para transmitir:")
            for cc in chromecasts:
                item = QListWidgetItem(f"{cc.get('friendly_name', 'Unknown')} ({cc.get('model_name', 'Unknown')}, {cc.get('host')}:{cc.get('port')})")
                self.list.addItem(item)
                logger.info(f"Listado: {cc.get('friendly_name')} ({cc.get('host')}:{cc.get('port')})")
        self.enable_ok()

    def on_discovery_error(self, error_msg):
        self.progress.setVisible(False)
        self.label.setText(f"Error en la búsqueda: {error_msg}")
        logger.error(f"Error en descubrimiento: {error_msg}")
        QMessageBox.critical(self, "Error", f"Error al buscar dispositivos:\n{error_msg}")

    def enable_ok(self):
        selected = bool(self.list.selectedItems())
        self.ok_btn.setEnabled(selected)
        self.play_pause_btn.setEnabled(selected and any(self.current_casts))
        self.stop_btn.setEnabled(selected and any(self.current_casts))
        self.volume_slider.setEnabled(selected)

    def get_selected(self):
        selected_casts = []
        selected_indices = [self.list.row(item) for item in self.list.selectedItems()]
        for idx in selected_indices:
            if 0 <= idx < len(self.chromecasts):
                cast_info = self.chromecasts[idx]
                logger.debug(f"cast_info dict: {cast_info}")
                try:
                    # CORRECTO: argumentos posicionales
                    chromecast = Chromecast(cast_info['host'], cast_info['port'])
                    chromecast.wait(timeout=5)
                    selected_casts.append(chromecast)
                    logger.info(f"Seleccionado manualmente: {cast_info['friendly_name']}")
                except Exception as e:
                    logger.error(f"Error al crear Chromecast para {cast_info['friendly_name']}: {e}")
        self.current_casts = selected_casts
        return selected_casts

    def toggle_play_pause_cast(self):
        for cast in self.current_casts:
            if cast and cast.media_controller:
                mc = cast.media_controller
                mc.update_status()
                if mc.status and mc.status.player_state in ["PLAYING", "BUFFERING"]:
                    mc.pause()
                    self.play_pause_btn.setText("▶ Reanudar")
                elif mc.status and mc.status.player_state == "PAUSED":
                    mc.play()
                    self.play_pause_btn.setText("⏸ Pausar")

    def set_cast_volume(self, value):
        for cast in self.current_casts:
            if cast:
                try:
                    cast.set_volume(value / 100.0)
                    logger.info(f"Volumen ajustado a {value}% en {cast.cast_info.friendly_name}")
                except Exception as e:
                    logger.error(f"Error al ajustar volumen en {cast.cast_info.friendly_name}: {e}")

    def stop_cast(self):
        for cast in self.current_casts:
            if cast and cast.media_controller:
                cast.media_controller.stop()
        self.play_pause_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        self.volume_slider.setEnabled(False)

    def closeEvent(self, event):
        try:
            for cast in self.current_casts:
                if cast:
                    cast.quit_app()
            if self.thread and self.thread.isRunning():
                self.thread.quit()
                self.thread.wait()
            event.accept()
        except Exception as e:
            logger.error(f"Error al cerrar DeviceDialog: {e}")
            event.accept()

# --- Clase para el frame de video ---
class VideoFrame(QFrame):
    def __init__(self, parent):
        super().__init__(parent)
        self.setStyleSheet("background-color: black; border-radius: 8px;")
        self.setMouseTracking(True)
        self.vlc_instance = None
        self.player = None
        self.is_fullscreen = False
        self.fullscreen_container = None
        self.controls = None
        self.current_media_url = None
        try:
            self.vlc_instance = VLCInstance()
            self.player = self.vlc_instance.media_player_new()
            if sys.platform == "win32":
                self.player.set_hwnd(self.winId())
            elif sys.platform.startswith("linux"):
                self.player.set_xwindow(self.winId())
            elif sys.platform == "darwin":
                self.player.set_nsobject(int(self.winId()))
        except Exception as e:
            error_msg = (
                f"No se pudo inicializar VLC:\n{e}\n\n"
                f"Asegúrate de que VLC esté instalado en {vlc_path} y sea compatible con Python {sys.version}.\n"
                f"Posibles causas:\n"
                f"- VLC no instalado: Descarga desde https://www.videolan.org/vlc/.\n"
                f"- Arquitectura incompatible: Usa VLC 64-bit para Python 64-bit o VLC 32-bit para Python 32-bit.\n"
                f"- Antivirus: Añade {vlc_path} como excepción.\n"
                f"- Módulo python-vlc: Asegúrate de que esté instalado (`pip install python-vlc`)."
            )
            logger.error(error_msg)
            print(error_msg)
            self.player = None

    def play_media(self, media_url, pos=0):
        if not self.player:
            return
        try:
            if self.player.is_playing():
                self.player.stop()
                QTimer.singleShot(100, lambda: self._set_media(media_url, pos))
            else:
                self._set_media(media_url, pos)
        except Exception as e:
            logger.error(f"No se pudo reproducir el canal: {e}")
            QMessageBox.critical(self, "Error", f"No se pudo reproducir el canal:\n{e}")

    def _set_media(self, media_url, pos):
        try:
            self.current_media_url = media_url
            self._media = self.vlc_instance.media_new(media_url)
            self.player.set_media(self._media)
            if sys.platform == "win32":
                hwnd = self.fullscreen_container.winId() if self.is_fullscreen else self.winId()
                self.player.set_hwnd(hwnd)
            elif sys.platform.startswith("linux"):
                xwindow = self.fullscreen_container.winId() if self.is_fullscreen else self.winId()
                self.player.set_xwindow(xwindow)
            elif sys.platform == "darwin":
                nsobject = int(self.fullscreen_container.winId() if self.is_fullscreen else self.winId())
                self.player.set_nsobject(nsobject)
            self.player.play()
            if pos > 0:
                QTimer.singleShot(1000, lambda: self.player.set_time(pos))
            QTimer.singleShot(1500, self.show_tracks)
        except Exception as e:
            logger.error(f"Error en _set_media: {e}")
            QMessageBox.critical(self, "Error", f"No se pudo configurar el medio:\n{e}")

    def toggle_play_pause(self):
        if self.player:
            try:
                if self.player.is_playing():
                    self.player.pause()
                    if self.controls:
                        self.controls.play_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "play_arrow.svg")))
                else:
                    self.player.play()
                    if self.controls:
                        self.controls.play_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "pause.svg")))
            except Exception as e:
                logger.error(f"No se pudo pausar/reanudar: {e}")
                QMessageBox.critical(self, "Error", f"No se pudo pausar/reanudar:\n{e}")

    def stop(self):
        if self.player:
            try:
                self.player.stop()
                if self.controls:
                    self.controls.play_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "play_arrow.svg")))
            except Exception as e:
                logger.error(f"No se pudo detener: {e}")
                QMessageBox.critical(self, "Error", f"No se pudo detener:\n{e}")

    def set_volume(self, value):
        if self.player:
            try:
                self.player.audio_set_volume(value)
            except Exception as e:
                logger.error(f"No se pudo ajustar el volumen: {e}")
                QMessageBox.critical(self, "Error", f"No se pudo ajustar el volumen:\n{e}")

    def seek_position(self, value):
        if self.player:
            length = self.player.get_length()
            if length > 0:
                try:
                    self.player.set_time(int(length * value / 1000))
                except Exception as e:
                    logger.error(f"No se pudo buscar posición: {e}")
                    QMessageBox.critical(self, "Error", f"No se pudo buscar posición:\n{e}")

    def skip(self, seconds):
        if self.player:
            try:
                self.player.set_time(self.player.get_time() + seconds * 1000)
            except Exception as e:
                logger.error(f"No se pudo avanzar/retroceder: {e}")
                QMessageBox.critical(self, "Error", f"No se pudo avanzar/retroceder:\n{e}")

    def show_tracks(self):
        if not self.player:
            return
        try:
            tracks = self.player.video_get_spu_description()
            if tracks and len(tracks) > 1:
                menu = QMenu("Subtítulos", self)
                menu.setStyleSheet("QMenu { background: #2e3b4e; color: #e0e7ff; border-radius: 6px; } QMenu::item:selected { background: #0288d1; }")
                for idx, (track_id, name) in enumerate(tracks):
                    act = QAction(name, self)
                    act.setCheckable(True)
                    act.setChecked(self.player.video_get_spu() == track_id)
                    act.triggered.connect(lambda checked, tid=track_id: self.player.video_set_spu(tid))
                    menu.addAction(act)
                menu.popup(self.mapToGlobal(self.pos()))
            audios = self.player.audio_get_track_description()
            if audios and len(audios) > 1:
                menu = QMenu("Audio", self)
                menu.setStyleSheet("QMenu { background: #2e3b4e; color: #e0e7ff; border-radius: 6px; } QMenu::item:selected { background: #0288d1; }")
                for idx, (track_id, name) in enumerate(audios):
                    act = QAction(name, self)
                    act.setCheckable(True)
                    act.setChecked(self.player.audio_get_track() == track_id)
                    act.triggered.connect(lambda checked, tid=track_id: self.player.audio_set_track(tid))
                    menu.addAction(act)
                menu.popup(self.mapToGlobal(self.pos()))
        except Exception as e:
            logger.error(f"No se pudieron cargar subtítulos/audio: {e}")
            QMessageBox.critical(self, "Error", f"No se pudieron cargar subtítulos/audio:\n{e}")

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_fullscreen()
        super().mouseDoubleClickEvent(event)

    def toggle_fullscreen(self):
        if not self.player or not self.current_media_url:
            return
        try:
            was_playing = self.player.is_playing()
            current_position = self.player.get_time() if was_playing else 0
            current_volume = self.player.audio_get_volume()
            if was_playing:
                self.player.stop()
                QTimer.singleShot(200, lambda: self._toggle_fullscreen(was_playing, current_position, current_volume))
            else:
                self._toggle_fullscreen(was_playing, current_position, current_volume)
        except Exception as e:
            logger.error(f"Error en toggle_fullscreen: {e}")
            QMessageBox.critical(self, "Error", f"No se pudo cambiar a pantalla completa:\n{e}")

    def _toggle_fullscreen(self, was_playing, current_position, current_volume):
        try:
            if not self.is_fullscreen:
                self.is_fullscreen = True
                if not self.controls:
                    self.controls = self.parent().findChild(PlayerControls)
                if not self.controls:
                    raise ValueError("No se encontraron controles de reproducción")
                self.original_parent = self.parent()
                self.original_layout = self.original_parent.layout()
                self.original_index = self.original_layout.indexOf(self)
                self.original_controls_index = self.original_layout.indexOf(self.controls)
                # Crear un contenedor personalizado con manejo de tecla Escape
                class FullscreenContainer(QWidget):
                    def __init__(self, parent=None):
                        super().__init__(parent)
                        self.setMouseTracking(True)
                        self.setStyleSheet("background-color: black;")
                        self.video_frame = None
                    
                    def keyPressEvent(self, event):
                        # Manejar la tecla Escape para salir del modo pantalla completa
                        if event.key() == Qt.Key.Key_Escape and self.video_frame and self.video_frame.is_fullscreen:
                            self.video_frame.toggle_fullscreen()
                        else:
                            # Llamar al método keyPressEvent original
                            super().keyPressEvent(event)
                
                self.fullscreen_container = FullscreenContainer()
                self.fullscreen_container.video_frame = self
                self.fullscreen_layout = QVBoxLayout(self.fullscreen_container)
                self.fullscreen_layout.setContentsMargins(0, 0, 0, 0)
                self.fullscreen_layout.setSpacing(0)
                self.setParent(self.fullscreen_container)
                self.controls.setParent(self.fullscreen_container)
                self.fullscreen_layout.addWidget(self)
                self.fullscreen_layout.addWidget(self.controls)
                self.fullscreen_container.showFullScreen()
                self.controls.setVisible(True)
                self.controls.raise_()
                self.controls.setStyleSheet("background-color: rgba(33, 44, 55, 0.95); border-radius: 12px;")
                self.controls.fullscreen_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "fullscreen_exit.svg")))
                # Reasignar handle de video a fullscreen
                try:
                    if sys.platform == "win32":
                        self.player.set_hwnd(self.fullscreen_container.winId())
                    elif sys.platform.startswith("linux"):
                        self.player.set_xwindow(self.fullscreen_container.winId())
                    elif sys.platform == "darwin":
                        self.player.set_nsobject(int(self.fullscreen_container.winId()))
                    
                    # Si hay un medio actual, volver a configurarlo para asegurar que se muestre en fullscreen
                    if self.current_media_url:
                        # Guardar la posición actual si estaba reproduciendo
                        current_time = self.player.get_time() if was_playing else 0
                        # Volver a configurar el medio
                        self._media = self.vlc_instance.media_new(self.current_media_url)
                        self.player.set_media(self._media)
                        # Siempre reproducir al entrar en pantalla completa para asegurar que se muestre el video
                        self.player.play()
                        if current_time > 0:
                            QTimer.singleShot(500, lambda: self.player.set_time(current_time))
                        # Si no estaba reproduciendo antes, pausar después de un breve momento
                        # para que se muestre el primer fotograma
                        if not was_playing:
                            QTimer.singleShot(100, self.player.pause)
                except Exception as e:
                    logger.error(f"Error al asignar handle de video en fullscreen: {e}")
            else:
                # Guardar el estado actual antes de cambiar
                was_playing_before_exit = self.player.is_playing()
                current_time = self.player.get_time() if was_playing_before_exit else 0
                
                # No pausar la reproducción para evitar interrupciones innecesarias
                
                # Cambiar el estado de pantalla completa
                self.is_fullscreen = False
                
                # Remover widgets del layout de pantalla completa
                self.fullscreen_layout.removeWidget(self)
                self.fullscreen_layout.removeWidget(self.controls)
                
                # Restaurar la jerarquía de widgets
                self.setParent(self.original_parent)
                self.controls.setParent(self.original_parent)
                
                # Asegurarse de que los widgets se inserten en el orden correcto
                if self.original_index < self.original_controls_index:
                    self.original_layout.insertWidget(self.original_index, self)
                    self.original_layout.insertWidget(self.original_controls_index, self.controls)
                else:
                    self.original_layout.insertWidget(self.original_controls_index, self.controls)
                    self.original_layout.insertWidget(self.original_index, self)
                
                # Asegurar que los widgets sean visibles y tengan el tamaño correcto
                self.setVisible(True)
                self.controls.setVisible(True)
                self.controls.setStyleSheet("background-color: rgba(33, 44, 55, 0.9); border-radius: 12px;")
                self.controls.fullscreen_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "fullscreen.svg")))
                
                # Ocultar y eliminar el contenedor de pantalla completa
                self.fullscreen_container.hide()
                self.fullscreen_container.deleteLater()
                self.fullscreen_container = None
                
                # Forzar actualización del layout
                self.original_parent.layout().update()
                QApplication.processEvents()
                
                # Reasignar handle de video al widget principal y reiniciar la reproducción
                try:
                    # Reasignar el handle de video
                    if sys.platform == "win32":
                        self.player.set_hwnd(self.winId())
                    elif sys.platform.startswith("linux"):
                        self.player.set_xwindow(self.winId())
                    elif sys.platform == "darwin":
                        self.player.set_nsobject(int(self.winId()))
                    
                    # Esperar un momento para que se apliquen los cambios
                    QTimer.singleShot(100, lambda: self._restore_playback(was_playing_before_exit, current_time))
                    
                    # Restaurar el volumen
                    if was_playing_before_exit:
                        self.player.audio_set_volume(current_volume)
                except Exception as e:
                    logger.error(f"Error al reasignar handle de video tras salir de fullscreen: {e}")
                    QMessageBox.warning(self, "Advertencia", f"Error al restaurar el video: {e}\nIntenta reproducir nuevamente.")
        except Exception as e:
            logger.error(f"Error en _toggle_fullscreen: {e}")
            QMessageBox.critical(self, "Error", f"No se pudo cambiar el modo de pantalla completa:\n{e}")
            
    def _restore_playback(self, was_playing, position):
        """Restaura la reproducción después de salir del modo pantalla completa"""
        try:
            if self.current_media_url:
                # Solo reasignar el handle de video sin reconfigurar el medio
                # para evitar reiniciar la reproducción
                if sys.platform == "win32":
                    self.player.set_hwnd(self.winId())
                elif sys.platform.startswith("linux"):
                    self.player.set_xwindow(self.winId())
                elif sys.platform == "darwin":
                    self.player.set_nsobject(int(self.winId()))
                
                # Forzar actualización del widget de video
                self.update()
                QApplication.processEvents()
                
                # Si había una posición guardada, restaurarla
                if position > 0:
                    QTimer.singleShot(100, lambda: self.player.set_time(position))
                
                # Solo reanudar la reproducción si estaba reproduciéndose antes
                if was_playing:
                    QTimer.singleShot(200, self.player.play)
        except Exception as e:
            logger.error(f"Error al restaurar la reproducción: {e}")
            QMessageBox.warning(self, "Advertencia", f"Error al restaurar la reproducción: {e}")

# --- Funciones de parseo M3U ---
group_title_pattern = re.compile(r'group-title="([^"]+)"')

def descargar_m3u(url):
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Referer': 'https://micaplay.net',
        'Connection': 'keep-alive',
        'Accept-Encoding': 'gzip, deflate',
    }
    cache_file = get_cache_filename(url)
    if not os.path.exists(CACHE_DIR):
        try:
            os.makedirs(CACHE_DIR)
            logger.info(f"Carpeta m3u_cache creada en: {os.path.abspath(CACHE_DIR)}")
        except Exception as e:
            logger.error(f"Error al crear carpeta m3u_cache: {e}")
    if os.path.exists(cache_file):
        cache_time = os.path.getmtime(cache_file)
        if time.time() - cache_time < CACHE_TIMEOUT:
            with open(cache_file, "r", encoding="utf-8") as f:
                return f.read()
    try:
        resp = requests.get(url, timeout=30, headers=headers)
        resp.raise_for_status()
        content = resp.text
        logger.info(f"Guardando archivo M3U en: {os.path.abspath(cache_file)}")
        with open(cache_file, "w", encoding="utf-8") as f:
            f.write(content)
        return content
    except requests.Timeout:
        return "ERROR: La solicitud ha superado el tiempo de espera."
    except requests.HTTPError as e:
        return f"ERROR: Error HTTP {e.response.status_code}: {e.response.reason}"
    except requests.ConnectionError:
        return "ERROR: No se pudo conectar al servidor."
    except requests.RequestException as e:
        return f"ERROR: Error en la solicitud: {e}"

def parsear_m3u_completo(contenido_m3u):
    canales = []
    extinf_pattern = re.compile(r'#EXTINF:(-?\d+)\s*(.*?),(.*)')
    attr_pattern = re.compile(r'([\w-]+)="([^"]*)"')
    lines = contenido_m3u.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith('#EXTINF:'):
            match = extinf_pattern.match(line)
            if match:
                duration, attrs_str, name = match.groups()
                canal = {'duration': duration, 'name': name.strip(), 'group': 'Otros', 'attributes': {}}
                attrs = dict(attr_pattern.findall(attrs_str))
                canal['group'] = attrs.get('group-title', canal['group'])
                canal['attributes'] = {k: v for k, v in attrs.items() if k != 'group-title'}
                i += 1
                while i < len(lines) and (not lines[i].strip() or lines[i].strip().startswith('#')):
                    i += 1
                if i < len(lines) and lines[i].strip():
                    url = lines[i].strip()
                    if url.startswith('http://') or url.startswith('https://'):
                        canal['url'] = url
                        canales.append(canal)
                        #logger.debug(f"Canal parseado: {canal['name']} con URL: {url}")
                    else:
                        logger.warning(f"URL inválida para canal {canal['name']}: {url}")
                else:
                    logger.warning(f"No se encontró URL para canal {canal['name']}")
        i += 1
    group_counts = {}
    for canal in canales:
        group = canal['group']
        group_counts[group] = group_counts.get(group, 0) + 1
    logger.info(f"Grupos encontrados: {group_counts}")
    return canales

def generar_m3u_filtrado(canales):
    try:
        m3u_content = "#EXTM3U\n"
        for canal in canales:
            name = canal.get('name', 'Unknown')
            group = canal.get('group', '')
            url = canal.get('url', '')
            tvg_id = canal.get('tvg-id', '')
            tvg_name = canal.get('tvg-name', '')
            tvg_logo = canal.get('tvg-logo', '')
            if not url:
                logger.warning(f"Canal sin URL: {group} - {name}")
                continue
            logger.debug(f"Generando M3U para canal: {group} - {name}, URL: {url}")
            m3u_content += f'#EXTINF:-1 tvg-id="{tvg_id}" tvg-name="{tvg_name}" tvg-logo="{tvg_logo}" group-title="{group}",{name}\n{url}\n'
        if m3u_content == "#EXTM3U\n":
            logger.warning("No se generó contenido M3U: no hay canales válidos")
        return m3u_content
    except Exception as e:
        logger.error(f"Error en generar_m3u_filtrado: {e}")
        return ""

def generar_txt(canales):
    try:
        txt_content = ""
        for canal in canales:
            name = canal.get('name', 'Unknown')
            group = canal.get('group', '')
            url = canal.get('url', '')
            if not url:
                logger.warning(f"Canal sin URL: {group} - {name}")
                continue
            logger.debug(f"Generando TXT para canal: {group} - {name}, URL: {url}")
            txt_content += f"{group} - {name}: {url}\n"
        if not txt_content:
            logger.warning("No se generó contenido TXT: no hay canales válidos")
        return txt_content
    except Exception as e:
        logger.error(f"Error en generar_txt: {e}")
        return ""

# --- Hilo para descargar M3U ---
class DescargarThread(QThread):
    finished = pyqtSignal(str)
    def __init__(self, url):
        super().__init__()
        self.url = url
    def run(self):
        result = descargar_m3u(self.url)
        self.finished.emit(result)

# --- Hilo para verificar canales ---
class VerificarCanalesThread(QThread):
    finished = pyqtSignal(list)
    def __init__(self, canales):
        super().__init__()
        self.canales = canales
    def run(self):
        activos = []
        inactivos = []
        max_workers = 20  # Aumenta el número de hilos
        def check_channel(canal):
            try:
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                    'Accept': '*/*'
                }
                # Usar GET con stream=True y timeout bajo
                resp = requests.get(canal['url'], timeout=1, headers=headers, stream=True, allow_redirects=True)
                if resp.status_code in [200, 206]:
                    return canal, True
                return canal, False
            except requests.RequestException:
                return canal, False
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(check_channel, canal) for canal in self.canales]
            for future in as_completed(futures):
                canal, is_active = future.result()
                if is_active:
                    activos.append(canal)
                else:
                    inactivos.append(canal)
        self.finished.emit((activos, inactivos))

# --- Diálogo de bienvenida ---
class BienvenidaDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Bienvenido al Laboratorio Python")
        self.setFixedSize(500, 340)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        label = QLabel("¡Bienvenido al Laboratorio Python!")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        layout.addWidget(label)
        texto = (
            "Este script te permite descargar, filtrar y crear listas M3U personalizadas de IPTV.\n\n"
            "1. Selecciona los grupos.\n"
            "2. Selecciona los canales.\n"
            "3. Verifica los canales activos.\n"
            "4. Guarda tu lista personalizada.\n"
            "5. Reproduce tu lista personalizada.\n\n"
            "¡Disfruta la experiencia!"
        )
        textedit = QTextEdit()
        textedit.setReadOnly(True)
        textedit.setPlainText(texto)
        textedit.setStyleSheet("background: #2e3b4e; color: #e0e7ff; border-radius: 6px; padding: 8px;")
        layout.addWidget(textedit)
        founders = QLabel("Fundadores: Percia, Charly, Cesar y Paula")
        founders.setAlignment(Qt.AlignmentFlag.AlignCenter)
        founders.setStyleSheet("color: #0288d1; font-weight: bold; font-size: 14px; background: transparent;")
        layout.addWidget(founders)
        btn = QPushButton("Comenzar")
        btn.setStyleSheet("font-size: 14px; padding: 10px;")
        btn.clicked.connect(self.accept)
        layout.addWidget(btn)
        self.center()

    def center(self):
        qr = self.frameGeometry()
        cp = QApplication.primaryScreen().availableGeometry().center()
        qr.moveCenter(cp)
        self.move(qr.topLeft())

# --- Clase principal de la GUI ---
class M3UGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Laboratorio Python - Lista M3U Personalizada | by Charly")
        self.setMinimumSize(900, 700)
        self.config = load_config()
        self.favorites = set(self.config.get("favorites", []))
        self.canales = []
        self.unique_groups = []
        self.group_checkboxes = {}
        self.selected_groups = set()
        self.selected_channels_by_group = {}
        self.current_group_showing = None
        self.filtered_canales = []
        self.activos_canales = []
        self.m3u_dir = os.path.join(os.getcwd(), "m3u")
        if not os.path.exists(self.m3u_dir):
            os.makedirs(self.m3u_dir)
        self.playback_canales = []
        self.playback_verified = False
        self.current_channel_url = None
        self.current_index = -1
        self.pip_window = None
        self.current_cast = None
        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(12, 12, 12, 12)
        self.tabs = QTabWidget()
        self.tabs.setFont(QFont("Segoe UI", 11))
        main_layout.addWidget(self.tabs)

        # --- PESTAÑA 1: Selección de grupos ---
        tab1 = QWidget()
        tab1_layout = QVBoxLayout(tab1)
        tab1_layout.setSpacing(10)
        url_layout = QHBoxLayout()
        url_label = QLabel("URL de la Lista M3U Plus:")
        url_label.setFont(QFont("Segoe UI", 12))
        self.url_entry = QLineEdit()
        self.url_entry.setPlaceholderText("http://tu_lista.m3u")
        self.load_button = QPushButton("Cargar Grupos")
        self.load_button.setFont(QFont("Segoe UI", 12))
        url_layout.addWidget(url_label)
        url_layout.addWidget(self.url_entry)
        url_layout.addWidget(self.load_button)
        self.load_button.clicked.connect(self.load_groups)
        tab1_layout.addLayout(url_layout)

        self.groups_box = QGroupBox("Selecciona los grupos de canales:")
        self.groups_box.setFont(QFont("Segoe UI", 12))
        groups_layout = QVBoxLayout()
        self.groups_scroll = QScrollArea()
        self.groups_scroll.setWidgetResizable(True)
        self.groups_widget = QWidget()
        self.groups_layout = QVBoxLayout(self.groups_widget)
        self.groups_layout.setSpacing(8)
        self.groups_scroll.setWidget(self.groups_widget)
        self.groups_scroll.setMinimumHeight(200)
        self.groups_scroll.setMaximumHeight(240)
        groups_layout.addWidget(self.groups_scroll)
        self.groups_box.setLayout(groups_layout)
        tab1_layout.addWidget(self.groups_box)

        self.next1_button = QPushButton("Siguiente")
        self.next1_button.setFont(QFont("Segoe UI", 12))
        self.next1_button.clicked.connect(self.go_to_channels_tab)
        self.next1_button.setEnabled(False)
        self.next1_button.clicked.connect(self.update_channels)
        tab1_layout.addWidget(self.next1_button)
        self.tabs.addTab(tab1, "1. Grupos")

        # --- PESTAÑA 2: Selección de canales ---
        tab2 = QWidget()
        tab2_layout = QVBoxLayout(tab2)
        tab2_layout.setSpacing(10)
        self.groups_list = QListWidget()
        self.groups_list.setToolTip("Haz clic en un grupo para ver sus canales")
        self.groups_list.setFont(QFont("Segoe UI", 11))
        self.groups_list.itemClicked.connect(self.show_group_channels)
        tab2_layout.addWidget(QLabel("Grupos seleccionados:", font=QFont("Segoe UI", 12)))
        tab2_layout.addWidget(self.groups_list)

        tab2_layout.addWidget(QLabel("Canales del grupo seleccionado:", font=QFont("Segoe UI", 12)))
        self.channel_search = QLineEdit()
        self.channel_search.setPlaceholderText("Buscar canal...")
        self.channel_search.setFont(QFont("Segoe UI", 11))
        self.channel_search.textChanged.connect(self.filter_channels_list)
        tab2_layout.addWidget(self.channel_search)

        btns_layout = QHBoxLayout()
        self.btn_sel_all = QPushButton("Seleccionar visibles")
        self.btn_sel_all.setFont(QFont("Segoe UI", 12))
        self.btn_unsel_all = QPushButton("Deseleccionar visibles")
        self.btn_unsel_all.setFont(QFont("Segoe UI", 12))
        btns_layout.addWidget(self.btn_sel_all)
        btns_layout.addWidget(self.btn_unsel_all)
        tab2_layout.addLayout(btns_layout)
        self.btn_sel_all.clicked.connect(self.select_all_visible_channels)
        self.btn_unsel_all.clicked.connect(self.unselect_all_visible_channels)

        self.channels_listwidget = QListWidget()
        self.channels_listwidget.setFont(QFont("Segoe UI", 11))
        self.channels_listwidget.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.channels_listwidget.itemChanged.connect(self.update_channel_selection_from_listwidget)
        tab2_layout.addWidget(self.channels_listwidget)

        self.next2_button = QPushButton("Siguiente")
        self.next2_button.setFont(QFont("Segoe UI", 12))
        self.next2_button.clicked.connect(self.go_to_verification_tab)
        tab2_layout.addWidget(self.next2_button)
        self.tabs.addTab(tab2, "2. Canales")

        # --- PESTAÑA 3: Verificación de canales activos ---
        tab3 = QWidget()
        tab3_layout = QVBoxLayout(tab3)
        tab3_layout.setSpacing(10)
        self.verif_label = QLabel("Haz clic en 'Verificar canales activos' para comprobar el estado de los canales seleccionados.")
        self.verif_label.setFont(QFont("Segoe UI", 12))
        tab3_layout.addWidget(self.verif_label)
        self.verif_button = QPushButton("Verificar canales activos")
        self.verif_button.setFont(QFont("Segoe UI", 12))
        self.verif_button.clicked.connect(self.verificar_canales_activos)
        tab3_layout.addWidget(self.verif_button)
        self.verif_list = QListWidget()
        self.verif_list.setFont(QFont("Segoe UI", 11))
        tab3_layout.addWidget(self.verif_list)
        self.next3_button = QPushButton("Siguiente")
        self.next3_button.setFont(QFont("Segoe UI", 12))
        self.next3_button.clicked.connect(self.go_to_save_tab)
        self.next3_button.setEnabled(False)
        tab3_layout.addWidget(self.next3_button)
        self.tabs.addTab(tab3, "3. Verificar")

        # --- PESTAÑA 4: Guardar canales activos ---
        tab4 = QWidget()
        tab4_layout = QVBoxLayout(tab4)
        tab4_layout.setSpacing(10)
        tab4_layout.addWidget(QLabel("Canales activos listos para guardar:", font=QFont("Segoe UI", 12)))
        self.save_list = QListWidget()
        self.save_list.setFont(QFont("Segoe UI", 11))
        tab4_layout.addWidget(self.save_list)
        save_layout = QHBoxLayout()
        self.save_path_entry = QLineEdit()
        self.save_path_entry.setPlaceholderText("nombre_de_tu_lista")
        self.save_path_entry.setText("mi_lista_personalizada")
        self.save_path_entry.setFont(QFont("Segoe UI", 11))
        self.save_button_m3u = QPushButton("Guardar M3U")
        self.save_button_m3u.setFont(QFont("Segoe UI", 12))
        self.save_button_txt = QPushButton("Guardar TXT")
        self.save_button_txt.setFont(QFont("Segoe UI", 12))
        save_layout.addWidget(QLabel("Nombre de archivo:", font=QFont("Segoe UI", 12)))
        save_layout.addWidget(self.save_path_entry)
        save_layout.addWidget(self.save_button_m3u)
        save_layout.addWidget(self.save_button_txt)
        tab4_layout.addLayout(save_layout)
        self.tabs.addTab(tab4, "4. Guardar")
        self.save_button_m3u.clicked.connect(self.save_filtered_list_m3u)
        self.save_button_txt.clicked.connect(self.save_filtered_list_txt)
        save_layout.addWidget(QLabel("Nombre de archivo:", font=QFont("Segoe UI", 12)))
        save_layout.addWidget(self.save_path_entry)
        save_layout.addWidget(self.save_button_m3u)
        save_layout.addWidget(self.save_button_txt)
        tab4_layout.addLayout(save_layout)
        
        # --- PESTAÑA 5: Reproducir lista M3U ---
        tab5 = QWidget()
        tab5_layout = QHBoxLayout(tab5)
        tab5_layout.setSpacing(12)

        left_panel = QVBoxLayout()
        left_panel.setSpacing(10)
        left_panel.setContentsMargins(0, 0, 0, 0)

        self.playback_file_entry = QLineEdit()
        self.playback_file_entry.setPlaceholderText("Selecciona el archivo M3U a reproducir")
        self.playback_file_entry.setFont(QFont("Segoe UI", 11))
        left_panel.addWidget(self.playback_file_entry)

        self.playback_browse_btn = QPushButton("Buscar Archivo")
        self.playback_browse_btn.setFont(QFont("Segoe UI", 12))
        self.playback_browse_btn.clicked.connect(self.playback_browse_file)
        left_panel.addWidget(self.playback_browse_btn)

        self.playback_load_btn = QPushButton("Cargar Lista")
        self.playback_load_btn.setFont(QFont("Segoe UI", 12))
        self.playback_load_btn.clicked.connect(self.playback_load_list)
        left_panel.addWidget(self.playback_load_btn)

        self.channel_tree = QTreeWidget()
        self.channel_tree.setHeaderLabels(["Grupo / Canal"])
        self.channel_tree.setColumnCount(1)
        self.channel_tree.setMinimumWidth(250)
        self.channel_tree.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.channel_tree.setFont(QFont("Segoe UI", 11))
        left_panel.addWidget(self.channel_tree)

        tab5_layout.addLayout(left_panel, 1)

        right_panel = QVBoxLayout()
        right_panel.setSpacing(10)
        right_panel.setContentsMargins(0, 0, 0, 0)

        self.video_frame = VideoFrame(self)
        self.video_frame.setMinimumHeight(300)
        right_panel.addWidget(self.video_frame)

        self.controls = PlayerControls(self)
        self.controls.setMaximumHeight(60)
        self.controls.setMinimumHeight(60)
        self.controls.play_btn.clicked.connect(self.playback_play_channel)
        self.controls.stop_btn.clicked.connect(self.video_frame.stop)
        self.controls.slider.sliderMoved.connect(self.video_frame.seek_position)
        self.controls.prev_btn.clicked.connect(self.playback_previous_channel)
        self.controls.next_btn.clicked.connect(self.playback_next_channel)
        self.controls.rew_btn.clicked.connect(lambda: self.video_frame.skip(-10))
        self.controls.fwd_btn.clicked.connect(lambda: self.video_frame.skip(10))
        self.controls.volume_slider.valueChanged.connect(self.video_frame.set_volume)
        self.controls.pip_btn.clicked.connect(self.open_pip)
        self.controls.cast_btn.clicked.connect(self.cast_to_chromecast)
        self.controls.fullscreen_btn.clicked.connect(self.video_frame.toggle_fullscreen)
        right_panel.addWidget(self.controls)

        tab5_layout.addLayout(right_panel, 3)

        self.tabs.addTab(tab5, "5. Reproducir")

    def update_selected_groups(self):
        try:
            self.selected_groups = set()
            for i in range(self.groups_scroll.count()):
                item = self.groups_scroll.item(i)
                if item.checkState() == Qt.CheckState.Checked:
                    self.selected_groups.add(item.text())
            logger.info(f"Grupos seleccionados: {self.selected_groups}")
            self.next1_button.setEnabled(bool(self.selected_groups))
        except Exception as e:
            logger.error(f"Error en update_selected_groups: {e}")
            QMessageBox.critical(self, "Error", f"Error al actualizar los grupos seleccionados:\n{e}")

    def update_channel_selection_from_listwidget(self, item):
        try:
            group = self.current_group_showing
            if not group:
                return
            canal = item.data(Qt.ItemDataRole.UserRole)
            if not canal:
                return
            canal_name = canal['name']
            if item.checkState() == Qt.CheckState.Checked:
                self.selected_channels_by_group.setdefault(group, set()).add(canal_name)
            else:
                self.selected_channels_by_group.get(group, set()).discard(canal_name)
            self.next2_button.setEnabled(any(self.selected_channels_by_group.get(g, set()) for g in self.selected_groups))
        except Exception as e:
            logger.error(f"Error en update_channel_selection_from_listwidget: {e}")
            QMessageBox.critical(self, "Error", f"Error al actualizar la selección de canales:\n{e}")

    def load_groups(self):
        try:
            if not hasattr(self, 'url_entry'):
                logger.error("Widget url_entry no encontrado en M3UGUI.")
                QMessageBox.critical(self, "Error", "No se encontró el campo de entrada de URL. Verifique la inicialización de la interfaz.")
                return
            url = self.url_entry.text().strip()
            if not url:
                logger.error("No se proporcionó ninguna URL.")
                QMessageBox.warning(self, "Advertencia", "Por favor ingrese una URL válida.")
                return
            logger.info(f"Descargando lista M3U desde: {url}")
            contenido_m3u = descargar_m3u(url)  # Usar la función descargar_m3u
            if contenido_m3u.startswith("ERROR:"):
                logger.error(f"Error al descargar la lista: {contenido_m3u}")
                QMessageBox.critical(self, "Error", f"No se pudo descargar la lista M3U:\n{contenido_m3u}")
                return
            if not contenido_m3u.strip().startswith('#EXTM3U'):
                logger.error("El contenido descargado no es una lista M3U válida.")
                QMessageBox.critical(self, "Error", "El contenido descargado no es una lista M3U válida.")
                return
            logger.debug(f"Contenido M3U recibido (primeros 100 caracteres): {contenido_m3u[:100]}")
            self.canales = parsear_m3u_completo(contenido_m3u)
            self.groups_layout.removeWidget(self.groups_scroll)
            self.groups_scroll.deleteLater()
            self.groups_scroll = QListWidget()
            self.groups_scroll.setFont(QFont("Segoe UI", 11))
            self.groups_box.layout().addWidget(self.groups_scroll)
            groups = sorted(set(canal['group'] for canal in self.canales))
            for group in groups:
                item = QListWidgetItem(group)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Unchecked)
                self.groups_scroll.addItem(item)
            self.groups_scroll.itemChanged.connect(self.update_selected_groups)
            logger.info(f"Grupos cargados: {len(groups)}")
            self.next1_button.setEnabled(bool(groups))
        except Exception as e:
            logger.error(f"Error al cargar la lista M3U: {e}")
            QMessageBox.critical(self, "Error", f"No se pudo cargar la lista M3U:\n{e}")

    def on_load_finished(self, result, progress):
        try:
            for i in reversed(range(self.groups_layout.count())):
                widget = self.groups_layout.itemAt(i).widget()
                if widget:
                    widget.setParent(None)
            self.unique_groups = []
            self.group_checkboxes = {}
            self.selected_groups = set()
            self.selected_channels_by_group = {}
            self.groups_list.clear()
            self.channels_listwidget.clear()
            self.next1_button.setEnabled(False)
            if result.startswith("ERROR:"):
                QMessageBox.critical(self, "Error", f"No se pudo descargar la lista:\n{result}")
                return
            self.canales = parsear_m3u_completo(result)
            if not self.canales:
                QMessageBox.warning(self, "Advertencia", "No se encontraron canales en la lista.")
                return
            grupos = set(canal.get('group', 'Otros') for canal in self.canales)
            self.unique_groups = sorted(grupos, key=str.lower)
            for grupo in self.unique_groups:
                checkbox = QCheckBox(grupo)
                checkbox.setFont(QFont("Segoe UI", 11))
                checkbox.stateChanged.connect(self.update_selected_groups)
                self.groups_layout.addWidget(checkbox)
                self.group_checkboxes[grupo] = checkbox
        except Exception as e:
            logger.error(f"Error al cargar la lista M3U: {e}")
            QMessageBox.critical(self, "Error", f"Error al cargar la lista M3U:\n{e}")
        finally:
            progress.setParent(None)
            self.load_button.setEnabled(True)

    def go_to_channels_tab(self):
        try:
            self.groups_list.clear()  # Limpiar la lista de grupos
            for group in self.selected_groups:
                self.groups_list.addItem(group)  # Añadir cada grupo seleccionado
                if group not in self.selected_channels_by_group:
                    self.selected_channels_by_group[group] = set()
            self.tabs.setCurrentIndex(1)  # Usar self.tabs en lugar de tab_widget
            if self.groups_list.count() > 0:
                self.groups_list.setCurrentRow(0)
                self.show_group_channels(self.groups_list.item(0))
        except Exception as e:
            logger.error(f"Error al cambiar a la pestaña de canales: {e}")
            QMessageBox.critical(self, "Error", f"Error al cambiar a la pestaña de canales:\n{e}")

    def go_to_verification_tab(self):
        try:
            self.filtered_canales = []
            for group in self.selected_groups:
                for canal in self.canales:
                    if canal['group'] == group and canal['name'] in self.selected_channels_by_group.get(group, set()):
                        self.filtered_canales.append(canal)
            if not self.filtered_canales:
                logger.error("No hay canales seleccionados para verificar.")
                QMessageBox.warning(self, "Advertencia", "Por favor, selecciona al menos un canal en la pestaña de canales.")
                return
            self.verif_list.clear()
            for canal in self.filtered_canales:
                self.verif_list.addItem(f"{canal['group']} - {canal['name']}")
            self.next3_button.setEnabled(False)
            self.tabs.setCurrentIndex(2)
        except Exception as e:
            logger.error(f"Error al cambiar a la pestaña de verificación: {e}")
            QMessageBox.critical(self, "Error", f"Error al cambiar a la pestaña de verificación:\n{e}")

    def go_to_save_tab(self):
        try:
            self.save_list.clear()
            logger.info(f"Preparando para mostrar {len(self.activos_canales)} canales activos en la pestaña 4")
            if not self.activos_canales:
                logger.warning("No hay canales activos para mostrar en la pestaña 4")
                QMessageBox.warning(self, "Advertencia", "No hay canales activos para guardar. Verifica los canales en la pestaña anterior.")
                return
            for canal in self.activos_canales:
                self.save_list.addItem(f"{canal['group']} - {canal['name']}")
            self.tabs.setCurrentIndex(3)
        except Exception as e:
            logger.error(f"Error al cambiar a la pestaña de guardar: {e}")
            QMessageBox.critical(self, "Error", f"Error al cambiar a la pestaña de guardar:\n{e}")

    def show_group_channels(self, item):
        try:
            group = item.text()
            self.current_group_showing = group
            self.channels_listwidget.clear()
            channels = [canal for canal in self.canales if canal['group'] == group]
            channels.sort(key=lambda x: x['name'].lower())
            for canal in channels:
                list_item = QListWidgetItem(canal['name'])
                list_item.setFlags(list_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                list_item.setCheckState(Qt.CheckState.Checked if canal['name'] in self.selected_channels_by_group.get(group, set()) else Qt.CheckState.Unchecked)
                list_item.setData(Qt.ItemDataRole.UserRole, canal)
                self.channels_listwidget.addItem(list_item)
            self.filter_channels_list()
            self.next2_button.setEnabled(any(self.selected_channels_by_group.get(g, set()) for g in self.selected_groups))
        except Exception as e:
            logger.error(f"Error en show_group_channels: {e}")
            QMessageBox.critical(self, "Error", f"Error al mostrar los canales del grupo:\n{e}")

    def filter_channels_list(self):
        try:
            search_text = self.channel_search.text().strip().lower()
            group = self.current_group_showing
            if not group:
                return
            self.channels_listwidget.clear()
            channels = [canal for canal in self.canales if canal['group'] == group]
            channels.sort(key=lambda x: x['name'].lower())
            for canal in channels:
                if search_text in canal['name'].lower():
                    list_item = QListWidgetItem(canal['name'])
                    list_item.setFlags(list_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    list_item.setCheckState(Qt.CheckState.Checked if canal['name'] in self.selected_channels_by_group.get(group, set()) else Qt.CheckState.Unchecked)
                    list_item.setData(Qt.ItemDataRole.UserRole, canal)
                    self.channels_listwidget.addItem(list_item)
        except Exception as e:
            logger.error(f"Error en filter_channels_list: {e}")
            QMessageBox.critical(self, "Error", f"Error al filtrar los canales:\n{e}")

    def select_all_visible_channels(self):
        try:
            group = self.current_group_showing
            if not group:
                return
            for i in range(self.channels_listwidget.count()):
                item = self.channels_listwidget.item(i)
                item.setCheckState(Qt.CheckState.Checked)
                canal = item.data(Qt.ItemDataRole.UserRole)
                self.selected_channels_by_group.setdefault(group, set()).add(canal['name'])
            self.next2_button.setEnabled(True)
        except Exception as e:
            logger.error(f"Error en select_all_visible_channels: {e}")
            QMessageBox.critical(self, "Error", f"Error al seleccionar todos los canales visibles:\n{e}")

    def unselect_all_visible_channels(self):
        try:
            group = self.current_group_showing
            if not group:
                return
            for i in range(self.channels_listwidget.count()):
                item = self.channels_listwidget.item(i)
                item.setCheckState(Qt.CheckState.Unchecked)
                canal = item.data(Qt.ItemDataRole.UserRole)
                self.selected_channels_by_group.get(group, set()).discard(canal['name'])
            self.next2_button.setEnabled(any(self.selected_channels_by_group.get(g, set()) for g in self.selected_groups))
        except Exception as e:
            logger.error(f"Error en unselect_all_visible_channels: {e}")
            QMessageBox.critical(self, "Error", f"Error al deseleccionar todos los canales visibles:\n{e}")

    def verificar_canales_activos(self):
        try:
            self.filtered_canales = []
            for group in self.selected_groups:
                for canal in self.canales:
                    if canal['group'] == group and canal['name'] in self.selected_channels_by_group.get(group, set()):
                        self.filtered_canales.append(canal)
            if not self.filtered_canales:
                logger.error("No hay canales seleccionados para verificar.")
                QMessageBox.warning(self, "Advertencia", "Por favor, selecciona al menos un canal en la pestaña de canales.")
                return
            self.verif_button.setEnabled(False)
            self.verif_label.setText("Verificando canales activos, por favor espera...")
            self.verif_list.clear()
            progress = QProgressBar(self)
            progress.setRange(0, 0)
            self.verif_button.parent().layout().insertWidget(self.verif_button.parent().layout().indexOf(self.verif_button) + 1, progress)
            self.verif_thread = VerificarCanalesThread(self.filtered_canales)
            self.verif_thread.finished.connect(lambda activos: self.on_verification_finished(activos, progress))
            self.verif_thread.start()
        except Exception as e:
            logger.error(f"Error en verificar_canales_activos: {e}")
            QMessageBox.critical(self, "Error", f"Error al verificar canales activos:\n{e}")
            self.verif_button.setEnabled(True)

    def update_channels(self):
        try:
            logger.info(f"Actualizando canales para grupos seleccionados: {self.selected_groups}")
            self.channels_listwidget.clear()  # Usar channels_listwidget en lugar de channels_scroll
            selected_channels = [
                canal for canal in self.canales 
                if canal['group'].strip().upper() in [g.strip().upper() for g in self.selected_groups]
            ]
            logger.info(f"Canales encontrados para {self.selected_groups}: {len(selected_channels)}")
            if not selected_channels:
                logger.warning(f"No se encontraron canales para los grupos: {self.selected_groups}")
                QMessageBox.warning(self, "Advertencia", f"No se encontraron canales para los grupos seleccionados: {self.selected_groups}")
                return
            for canal in selected_channels:
                item_text = f"{canal['group']} - {canal['name']}"
                item = QListWidgetItem(item_text)
                item.setData(Qt.ItemDataRole.UserRole, canal)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Unchecked)
                self.channels_listwidget.addItem(item)  # Usar channels_listwidget
            logger.info(f"Canales añadidos a channels_listwidget: {self.channels_listwidget.count()}")
            self.next2_button.setEnabled(self.channels_listwidget.count() > 0)
        except Exception as e:
            logger.error(f"Error en update_channels: {e}")
            QMessageBox.critical(self, "Error", f"Error al actualizar los canales:\n{e}")

    def on_verification_finished(self, result, progress):
        try:
            activos, inactivos = result
            self.activos_canales = activos
            self.verif_list.clear()
            for canal in activos:
                self.verif_list.addItem(f"✓ {canal['group']} - {canal['name']}")
            for canal in inactivos:
                self.verif_list.addItem(f"✗ {canal['group']} - {canal['name']}")
            logger.info(f"Canales activos: {len(activos)}, inactivos: {len(inactivos)}")
            self.verif_label.setText(f"Verificación completada: {len(activos)} canales activos, {len(inactivos)} inactivos.")
            self.next3_button.setEnabled(bool(activos))
            progress.setParent(None)
            self.verif_button.setEnabled(True)
            if not activos:
                logger.error("No se encontraron canales activos.")
                QMessageBox.warning(self, "Advertencia", "No se encontraron canales activos.")
        except Exception as e:
            logger.error(f"Error en on_verification_finished: {e}")
            QMessageBox.critical(self, "Error", f"Error al procesar la verificación:\n{e}")
            self.verif_button.setEnabled(True)

    def save_filtered_list_m3u(self):
        try:
            if not self.activos_canales:
                logger.warning("No hay canales activos para guardar en M3U")
                QMessageBox.warning(self, "Advertencia", "No hay canales activos para guardar.")
                return
            # Asegurar que la carpeta m3u exista
            if not os.path.exists(self.m3u_dir):
                os.makedirs(self.m3u_dir)
                logger.info(f"Carpeta creada: {self.m3u_dir}")
            file_name = self.save_path_entry.text().strip()
            if not file_name:
                file_name = f"lista_personalizada_{int(time.time())}.m3u"
            elif not file_name.endswith(".m3u"):
                file_name += ".m3u"
            if any(c in file_name for c in r'<>:"/\|?*'):
                logger.error(f"Nombre de archivo inválido: {file_name}")
                QMessageBox.critical(self, "Error", "El nombre del archivo contiene caracteres inválidos.")
                return
            file_path = os.path.join(self.m3u_dir, file_name)
            m3u_content = generar_m3u_filtrado(self.activos_canales)
            if not m3u_content or m3u_content == "#EXTM3U\n":
                logger.error("No se generó contenido M3U válido")
                QMessageBox.critical(self, "Error", "No se pudo generar el contenido M3U. Verifica los canales activos.")
                return
            logger.debug(f"Contenido M3U generado:\n{m3u_content}")
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(m3u_content)
            logger.info(f"Lista M3U guardada en: {file_path}")
            QMessageBox.information(self, "Éxito", f"Lista M3U guardada en:\n{file_path}")

            # --- NUEVO: Mostrar la lista en la pestaña 5 ---
            self.playback_file_entry.setText(file_path)
            self.tabs.setCurrentIndex(4)  # Cambia a la pestaña 5 (índice 4)
            self.playback_load_list()     # Carga la lista en el árbol de canales

        except PermissionError as e:
            logger.error(f"Error de permisos al guardar M3U en {file_path}: {e}")
            QMessageBox.critical(self, "Error", f"No se pudo guardar la lista M3U debido a permisos insuficientes:\n{e}")
        except Exception as e:
            logger.error(f"Error al guardar la lista M3U: {e}")
            QMessageBox.critical(self, "Error", f"Error al guardar la lista M3U:\n{e}")

    def save_filtered_list_txt(self):
        try:
            if not self.activos_canales:
                logger.warning("No hay canales activos para guardar en TXT")
                QMessageBox.warning(self, "Advertencia", "No hay canales activos para guardar.")
                return
            # Asegurar que la carpeta m3u exista
            if not os.path.exists(self.m3u_dir):
                os.makedirs(self.m3u_dir)
                logger.info(f"Carpeta creada: {self.m3u_dir}")
            file_name = self.save_path_entry.text().strip()
            if not file_name:
                file_name = f"lista_personalizada_{int(time.time())}.txt"
            elif not file_name.endswith(".txt"):
                file_name += ".txt"
            if any(c in file_name for c in r'<>:"/\|?*'):
                logger.error(f"Nombre de archivo inválido: {file_name}")
                QMessageBox.critical(self, "Error", "El nombre del archivo contiene caracteres inválidos.")
                return
            file_path = os.path.join(self.m3u_dir, file_name)
            txt_content = generar_txt(self.activos_canales)
            if not txt_content:
                logger.error("No se generó contenido TXT válido")
                QMessageBox.critical(self, "Error", "No se pudo generar el contenido TXT. Verifica los canales activos.")
                return
            logger.debug(f"Contenido TXT generado:\n{txt_content}")
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(txt_content)
            logger.info(f"Lista TXT guardada en: {file_path}")
            QMessageBox.information(self, "Éxito", f"Lista TXT guardada en:\n{file_path}")
        except PermissionError as e:
            logger.error(f"Error de permisos al guardar TXT en {file_path}: {e}")
            QMessageBox.critical(self, "Error", f"No se pudo guardar la lista TXT debido a permisos insuficientes:\n{e}")
        except Exception as e:
            logger.error(f"Error al guardar la lista TXT: {e}")
            QMessageBox.critical(self, "Error", f"Error al guardar la lista TXT:\n{e}")

    def playback_browse_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Seleccionar archivo M3U", "", "Listas M3U (*.m3u *.m3u8);;Todos los archivos (*)")
        if file_path:
            self.playback_file_entry.setText(file_path)

    def playback_load_list(self):
        logger.info(f"Intentando cargar archivo M3U: {self.playback_file_entry.text()}")
        file_path = self.playback_file_entry.text().strip()
        if not file_path or not os.path.exists(file_path):
            logger.warning("No se seleccionó un archivo M3U válido o no existe")
            QMessageBox.warning(self, "Advertencia", "Por favor, selecciona un archivo M3U válido.")
            return
        self.playback_load_btn.setEnabled(False)
        progress = QProgressBar(self)
        progress.setRange(0, 0)
        self.playback_load_btn.parent().layout().insertWidget(self.playback_load_btn.parent().layout().indexOf(self.playback_load_btn) + 1, progress)
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                m3u_content = f.read()
            logger.info(f"Archivo M3U leído, {len(m3u_content.splitlines())} líneas encontradas")
            self.playback_canales = parsear_m3u_completo(m3u_content)
            if not self.playback_canales:
                logger.warning("El archivo M3U no contiene canales válidos")
                QMessageBox.warning(self, "Advertencia", "El archivo M3U no contiene canales válidos o está vacío.")
                progress.setParent(None)
                self.playback_load_btn.setEnabled(True)
                return
            grupos = {}
            for canal in self.playback_canales:
                grupo = canal.get('group', 'Otros')
                grupos.setdefault(grupo, []).append(canal)
            for canales in grupos.values():
                canales.sort(key=lambda x: x['name'].lower())
            self.grupos_ordenados = dict(sorted(grupos.items(), key=lambda x: x[0].lower()))
            self.channel_tree.clear()
            self.channel_items = []
            self.flat_channel_list = []
            for grupo, canales in self.grupos_ordenados.items():
                grupo_item = QTreeWidgetItem([grupo])
                grupo_item.setFlags(grupo_item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
                for canal in canales:
                    canal_item = QTreeWidgetItem([canal['name']])
                    canal_item.setData(0, Qt.ItemDataRole.UserRole, canal)
                    grupo_item.addChild(canal_item)
                    self.flat_channel_list.append((grupo, canal))
                self.channel_tree.addTopLevelItem(grupo_item)
                grupo_item.setExpanded(True)
            self.channel_tree.expandAll()
            self.channel_tree.repaint()
            QApplication.processEvents()
            logger.info(f"Árbol de canales actualizado: {len(self.grupos_ordenados)} grupos, {len(self.flat_channel_list)} canales")
            self.channel_tree.itemDoubleClicked.connect(self.on_channel_tree_double_clicked)
            progress.setParent(None)
            self.playback_load_btn.setEnabled(True)
            self.controls.prev_btn.setEnabled(True)
            self.controls.next_btn.setEnabled(True)
            self.controls.pip_btn.setEnabled(True)
            self.controls.cast_btn.setEnabled(True)
            self.controls.fullscreen_btn.setEnabled(True)
            self.controls.stop_btn.setEnabled(True)
            self.config["last_file"] = file_path
            save_config(self.config)
        except UnicodeDecodeError:
            logger.error("Error de codificación al leer el archivo M3U. Intentando con latin-1")
            try:
                with open(file_path, "r", encoding="latin-1") as f:
                    m3u_content = f.read()
                logger.info(f"Archivo M3U leído con latin-1, {len(m3u_content.splitlines())} líneas encontradas")
                self.playback_canales = parsear_m3u_completo(m3u_content)
                if not self.playback_canales:
                    logger.warning("El archivo M3U no contiene canales válidos")
                    QMessageBox.warning(self, "Advertencia", "El archivo M3U no contiene canales válidos o está vacío.")
                    progress.setParent(None)
                    self.playback_load_btn.setEnabled(True)
                    return
                grupos = {}
                for canal in self.playback_canales:
                    grupo = canal.get('group', 'Otros')
                    grupos.setdefault(grupo, []).append(canal)
                for canales in grupos.values():
                    canales.sort(key=lambda x: x['name'].lower())
                self.grupos_ordenados = dict(sorted(grupos.items(), key=lambda x: x[0].lower()))
                self.channel_tree.clear()
                self.channel_items = []
                self.flat_channel_list = []
                for grupo, canales in self.grupos_ordenados.items():
                    grupo_item = QTreeWidgetItem([grupo])
                    grupo_item.setFlags(grupo_item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
                    for canal in canales:
                        canal_item = QTreeWidgetItem([canal['name']])
                        canal_item.setData(0, Qt.ItemDataRole.UserRole, canal)
                        grupo_item.addChild(canal_item)
                        self.flat_channel_list.append((grupo, canal))
                    self.channel_tree.addTopLevelItem(grupo_item)
                    grupo_item.setExpanded(True)
                self.channel_tree.expandAll()
                self.channel_tree.repaint()
                QApplication.processEvents()
                logger.info(f"Árbol de canales actualizado con latin-1: {len(self.grupos_ordenados)} grupos, {len(self.flat_channel_list)} canales")
                self.channel_tree.itemDoubleClicked.connect(self.on_channel_tree_double_clicked)
                progress.setParent(None)
                self.playback_load_btn.setEnabled(True)
                self.controls.prev_btn.setEnabled(True)
                self.controls.next_btn.setEnabled(True)
                self.controls.pip_btn.setEnabled(True)
                self.controls.cast_btn.setEnabled(True)
                self.controls.fullscreen_btn.setEnabled(True)
                self.controls.stop_btn.setEnabled(True)
                self.config["last_file"] = file_path
                save_config(self.config)
            except Exception as e:
                logger.error(f"Error al cargar archivo M3U con latin-1: {e}")
                QMessageBox.critical(self, "Error", f"No se pudo cargar el archivo M3U:\n{e}")
                progress.setParent(None)
                self.playback_load_btn.setEnabled(True)
        except Exception as e:
            logger.error(f"Error al cargar archivo M3U: {e}")
            QMessageBox.critical(self, "Error", f"No se pudo cargar el archivo M3U:\n{e}")
            progress.setParent(None)
            self.playback_load_btn.setEnabled(True)

    def on_channel_tree_double_clicked(self, item, column):
        canal = item.data(0, Qt.ItemDataRole.UserRole)
        if canal:
            self.current_channel_url = canal['url']
            self.current_index = self.flat_channel_list.index((canal['group'], canal))
            self.video_frame.play_media(self.current_channel_url)
            self.controls.play_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "pause.svg")))

    def playback_play_channel(self):
        selected_items = self.channel_tree.selectedItems()
        if not selected_items:
            logger.error("Por favor, selecciona un canal para reproducir.")
            QMessageBox.warning(self, "Advertencia", "Por favor, selecciona un canal para reproducir.")
            return
        item = selected_items[0]
        canal = item.data(0, Qt.ItemDataRole.UserRole)
        if canal:
            idx = self.flat_channel_list.index((canal['group'], canal))
            if self.current_index == idx and self.current_channel_url == canal['url']:
                if self.video_frame.player.is_playing():
                    self.video_frame.player.pause()
                    self.controls.play_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "play_arrow.svg")))
                else:
                    self.video_frame.player.play()
                    self.controls.play_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "pause.svg")))
                return
            self.current_index = idx
            self.current_channel_url = canal['url']
            self.video_frame.play_media(self.current_channel_url)
            self.controls.play_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "pause.svg")))

    def playback_previous_channel(self):
        if not hasattr(self, "flat_channel_list") or not self.flat_channel_list:
            return
        if self.current_index is None or self.current_index <= 0:
            return
        self.current_index -= 1
        grupo, canal = self.flat_channel_list[self.current_index]
        self.current_channel_url = canal['url']
        items = self.channel_tree.findItems(grupo, Qt.MatchFlag.MatchExactly)
        if items:
            grupo_item = items[0]
            for i in range(grupo_item.childCount()):
                child = grupo_item.child(i)
                if child.text(0) == canal['name']:
                    self.channel_tree.setCurrentItem(child)
                    break
        self.video_frame.play_media(self.current_channel_url)
        self.controls.play_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "pause.svg")))

    def playback_next_channel(self):
        if not hasattr(self, "flat_channel_list") or not self.flat_channel_list:
            return
        if self.current_index is None or self.current_index >= len(self.flat_channel_list) - 1:
            return
        self.current_index += 1
        grupo, canal = self.flat_channel_list[self.current_index]
        self.current_channel_url = canal['url']
        items = self.channel_tree.findItems(grupo, Qt.MatchFlag.MatchExactly)
        if items:
            grupo_item = items[0]
            for i in range(grupo_item.childCount()):
                child = grupo_item.child(i)
                if child.text(0) == canal['name']:
                    self.channel_tree.setCurrentItem(child)
                    break
        self.video_frame.play_media(self.current_channel_url)
        self.controls.play_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "pause.svg")))

    def open_pip(self):
        if not self.current_channel_url or not hasattr(self, "flat_channel_list") or not self.flat_channel_list:
            logger.error("No hay canal seleccionado para abrir en PiP.")
            QMessageBox.warning(self, "Advertencia", "Por favor, selecciona un canal para abrir en modo PiP.")
            return
        try:
            if self.pip_window:
                self.pip_window.close()
                self.pip_window = None
            current_position = self.video_frame.player.get_time() if self.video_frame.player and self.video_frame.player.is_playing() else 0
            volume = self.controls.volume_slider.value()
            self.video_frame.stop()
            self.pip_window = PiPWindow(self.current_channel_url, self.pip_controls_callback, self.flat_channel_list, self.current_index, volume)
            self.pip_window.closed.connect(self.on_pip_closed)
            self.pip_window.show()
        except Exception as e:
            logger.error(f"Error al abrir PiP: {e}")
            QMessageBox.critical(self, "Error", f"Error al abrir la ventana PiP:\n{e}")

    def pip_controls_callback(self, action, pip_window):
        try:
            if action == "prev":
                if self.current_index is None or self.current_index <= 0:
                    return
                self.current_index -= 1
                grupo, canal = self.flat_channel_list[self.current_index]
                self.current_channel_url = canal['url']
                pip_window.media_url = self.current_channel_url
                pip_window.current_index = self.current_index
                pip_window.play_media(self.current_channel_url)
                items = self.channel_tree.findItems(grupo, Qt.MatchFlag.MatchExactly)
                if items:
                    grupo_item = items[0]
                    for i in range(grupo_item.childCount()):
                        child = grupo_item.child(i)
                        if child.text(0) == canal['name']:
                            self.channel_tree.setCurrentItem(child)
                            break
            elif action == "next":
                if self.current_index is None or self.current_index >= len(self.flat_channel_list) - 1:
                    return
                self.current_index += 1
                grupo, canal = self.flat_channel_list[self.current_index]
                self.current_channel_url = canal['url']
                pip_window.media_url = self.current_channel_url
                pip_window.current_index = self.current_index
                pip_window.play_media(self.current_channel_url)
                items = self.channel_tree.findItems(grupo, Qt.MatchFlag.MatchExactly)
                if items:
                    grupo_item = items[0]
                    for i in range(grupo_item.childCount()):
                        child = grupo_item.child(i)
                        if child.text(0) == canal['name']:
                            self.channel_tree.setCurrentItem(child)
                            break
        except Exception as e:
            logger.error(f"Error en pip_controls_callback: {e}")
            QMessageBox.critical(self, "Error", f"Error en el control de PiP:\n{e}")

    def on_pip_closed(self, url, pos, vol):
        try:
            self.pip_window = None
            if url and url == self.current_channel_url:
                self.video_frame.play_media(url, pos)
                self.video_frame.player.audio_set_volume(vol)
                self.controls.volume_slider.setValue(vol)
                self.controls.play_btn.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "pause.svg")))
        except Exception as e:
            logger.error(f"Error al cerrar PiP: {e}")
            QMessageBox.critical(self, "Error", f"Error al cerrar la ventana PiP:\n{e}")

    def cast_to_chromecast(self):
        if not self.current_channel_url:
            QMessageBox.warning(self, "Advertencia", "Por favor, selecciona un canal para transmitir.")
            return
        
        # Intentar detectar automáticamente dispositivos Android TV
        try:
            if 'auto_detect_android_tv' in sys.modules:
                logger.info("Ejecutando detección automática de dispositivos Android TV...")
                auto_detect_android_tv.auto_detect_and_update()
        except Exception as e:
            logger.error(f"Error en detección automática: {e}")
        
        self.discovery_thread = ChromecastDiscoveryThread()
        self.discovery_thread.discovered.connect(self.on_chromecast_discovered_multi)
        self.discovery_thread.error.connect(lambda msg: QMessageBox.critical(self, "Error", f"Error al buscar dispositivos: {msg}"))
        self.discovery_thread.start()

    def on_chromecast_discovered_multi(self, devices):
        # --- Agregar automáticamente dispositivos detectados al JSON de confianza ---
        trusted = load_trusted_devices()
        nuevos = []
        
        # Registrar todos los dispositivos encontrados para depuración
        logger.info(f"Dispositivos encontrados: {len(devices)}")
        for i, d in enumerate(devices):
            logger.info(f"Dispositivo {i+1}: {d.get('friendly_name', 'Sin nombre')} - Modelo: {d.get('model_name', 'Desconocido')} - IP: {d.get('host', 'Desconocida')}:{d.get('port', 'Desconocido')}")
        
        for d in devices:
            # Verificar si el dispositivo tiene la información mínima necesaria
            if not d.get('host') or d.get('host') == 'Unknown':
                logger.warning(f"Dispositivo {d.get('friendly_name', 'Sin nombre')} no tiene IP válida, intentando extraer de UUID")
                # Intentar extraer IP del UUID si está en formato compatible
                try:
                    uuid_str = d.get('uuid', '')
                    if uuid_str and '-' in uuid_str:
                        parts = uuid_str.split('-')
                        if len(parts) > 2:
                            potential_ip = parts[0]
                            if len(potential_ip) >= 8 and all(c in '0123456789abcdef' for c in potential_ip.lower()):
                                # Convertir posible dirección MAC o identificador a formato IP
                                d['host'] = f"192.168.1.{int(potential_ip[-2:], 16) % 254 + 1}"
                                logger.info(f"IP generada para {d.get('friendly_name', 'Sin nombre')}: {d['host']}")
                except Exception as e:
                    logger.error(f"Error al intentar extraer IP de UUID: {e}")
            
            # Buscar dispositivos que parezcan ser Chromecast o Android TV
            device_name = (d.get('model_name', '').lower() + ' ' + d.get('friendly_name', '').lower())
            is_android_tv = any(x in device_name for x in ['x88mini', 'x88', 'android tv', 'androidtv'])
            is_chromecast = any(x in device_name for x in ['chromecast', 'google tv', 'google cast'])
            
            if is_android_tv or is_chromecast:
                # Verificar si ya existe en dispositivos confiables
                if not any(td.get('host') == d.get('host') and td.get('port') == d.get('port') for td in trusted if td.get('host') and td.get('port')):
                    logger.info(f"Añadiendo nuevo dispositivo a confiables: {d.get('friendly_name', 'Sin nombre')} ({d.get('host', 'Unknown')}:{d.get('port', 8009)})")
                    nuevos.append(d)
                    
                    # Actualizar también devices.json si es un dispositivo Android TV
                    try:
                        if 'auto_detect_android_tv' in sys.modules and is_android_tv:
                            logger.info(f"Actualizando devices.json con dispositivo Android TV: {d.get('friendly_name', 'Sin nombre')} ({d.get('host', 'Unknown')}:{d.get('port', 8009)})")
                            devices_data = auto_detect_android_tv.load_devices()
                            
                            # Buscar si ya existe un dispositivo con nombre similar
                            target_names = ["x88mini13", "x88mini", "x88", "mini13"]
                            found = False
                            
                            for i, existing_device in enumerate(devices_data['devices']):
                                if any(name in existing_device['name'].lower() for name in target_names):
                                    # Actualizar el dispositivo existente
                                    devices_data['devices'][i]['ip'] = d['host']
                                    devices_data['devices'][i]['port'] = d['port']
                                    found = True
                                    break
                            
                            # Si no se encontró un dispositivo existente, agregar uno nuevo
                            if not found:
                                new_device = {
                                    "name": d['friendly_name'],
                                    "ip": d['host'],
                                    "port": d['port'],
                                    "endpoint": "/"
                                }
                                devices_data['devices'].append(new_device)
                            
                            auto_detect_android_tv.save_devices(devices_data)
                    except Exception as e:
                        logger.error(f"Error al actualizar devices.json: {e}")
        
        if nuevos:
            trusted.extend(nuevos)
            save_trusted_devices(trusted)

        # Unir dispositivos confiables y detectados (evitar duplicados por IP y puerto)
        dispositivos_validos = []
        seen = set()
        
        # Combinar todos los dispositivos (confiables + recién detectados)
        todos_dispositivos = trusted + devices
        
        # Filtrar dispositivos válidos
        for d in todos_dispositivos:
            # Verificar que el dispositivo tenga host y port
            if not d.get('host') or d.get('host') == 'Unknown' or not d.get('port'):
                logger.warning(f"Dispositivo {d.get('friendly_name', 'Sin nombre')} no tiene IP o puerto válidos, omitiendo")
                continue
                
            # Crear clave única para evitar duplicados
            key = (d.get('host'), d.get('port'))
            
            # Verificar si es un dispositivo compatible
            device_name = (d.get('model_name', '').lower() + ' ' + d.get('friendly_name', '').lower())
            is_compatible = any(x in device_name for x in ['chromecast', 'android tv', 'google tv', 'google cast', 'x88mini', 'x88', 'androidtv'])
            
            # Añadir a la lista si es válido y no está duplicado
            if key not in seen and is_compatible:
                # Asegurarse de que tenga un nombre amigable
                if not d.get('friendly_name') or d.get('friendly_name') == 'Unknown':
                    if 'x88' in device_name:
                        d['friendly_name'] = "Android TV Box"
                    elif 'chromecast' in device_name:
                        d['friendly_name'] = "Chromecast"
                    else:
                        d['friendly_name'] = f"Dispositivo en {d.get('host')}"
                
                dispositivos_validos.append(d)
                seen.add(key)
                logger.info(f"Dispositivo válido añadido: {d.get('friendly_name')} ({d.get('host')}:{d.get('port')})")

        if not dispositivos_validos:
            QMessageBox.warning(self, "Advertencia", "No se encontraron dispositivos Chromecast o Android TV en la red.")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Seleccionar dispositivos Chromecast/Android TV")
        layout = QVBoxLayout(dialog)
        label = QLabel("Selecciona uno o más dispositivos para transmitir:")
        layout.addWidget(label)
        list_widget = QListWidget()
        list_widget.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        for d in dispositivos_validos:
            # Asegurar que tengamos información completa para mostrar
            friendly_name = d.get('friendly_name', 'Dispositivo desconocido')
            host = d.get('host', 'IP desconocida')
            port = d.get('port', '8009')
            model = d.get('model_name', '')
            
            # Crear texto descriptivo para el dispositivo
            if model:
                display_text = f"{friendly_name} - {model} ({host}:{port})"
            else:
                display_text = f"{friendly_name} ({host}:{port})"
                
            # Guardar el dispositivo completo en los datos del item
            item = QListWidgetItem(display_text)
            item.setData(Qt.ItemDataRole.UserRole, d)
            list_widget.addItem(item)
        layout.addWidget(list_widget)
        btn_box = QHBoxLayout()
        ok_btn = QPushButton("Transmitir")
        cancel_btn = QPushButton("Cancelar")
        btn_box.addWidget(ok_btn)
        btn_box.addWidget(cancel_btn)
        layout.addLayout(btn_box)
        ok_btn.clicked.connect(dialog.accept)
        cancel_btn.clicked.connect(dialog.reject)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            selected_devices = [item.data(Qt.ItemDataRole.UserRole) for item in list_widget.selectedItems()]
            if not selected_devices:
                QMessageBox.warning(self, "Advertencia", "No seleccionaste ningún dispositivo.")
                return
            
            for device in selected_devices:
                # Registrar el intento de transmisión
                logger.info(f"Intentando transmitir a: {device.get('friendly_name')} ({device.get('host')}:{device.get('port')})")
                # Pasar el dispositivo completo al método de transmisión
                self.cast_with_pychromecast(self.current_channel_url, device)

    def cast_with_pychromecast(self, url, device_info=None):
        try:
            import pychromecast
            from pychromecast.controllers.media import MediaController
            
            # Verificar si tenemos un objeto de dispositivo o solo un nombre
            device_name = None
            device_ip = None
            device_port = None
            
            if isinstance(device_info, dict):
                # Es un objeto de dispositivo completo
                device_name = device_info.get('friendly_name')
                device_ip = device_info.get('host')
                device_port = device_info.get('port', 8009)
                logger.info(f"Usando información completa del dispositivo: {device_name} ({device_ip}:{device_port})")
            else:
                # Es solo un nombre de dispositivo (compatibilidad con versiones anteriores)
                device_name = device_info
                logger.info(f"Usando solo nombre del dispositivo: {device_name}")
            
            cast = None
            
            # Intentar conectar usando IP y puerto si están disponibles
            if device_ip and device_port:
                try:
                    logger.info(f"Intentando conectar directamente a {device_ip}:{device_port}")
                    cast = pychromecast.Chromecast(host=device_ip, port=device_port)
                    cast.wait(timeout=10)  # Esperar hasta 10 segundos para la conexión
                except Exception as direct_err:
                    logger.warning(f"No se pudo conectar directamente a {device_ip}:{device_port}: {direct_err}")
                    cast = None
            
            # Si la conexión directa falló o no teníamos IP/puerto, intentar por descubrimiento
            if not cast:
                logger.info("Intentando descubrir dispositivos en la red...")
                chromecasts, browser = pychromecast.get_chromecasts(timeout=10)
                
                for cc in chromecasts:
                    # Si tenemos nombre, buscar por nombre
                    if device_name and cc.cast_info.friendly_name == device_name:
                        cast = cc
                        break
                    # Si tenemos IP, buscar por IP
                    elif device_ip and cc.cast_info.host == device_ip:
                        cast = cc
                        break
            
            # Si no encontramos el dispositivo
            if not cast:
                error_msg = f"No se encontró el dispositivo '{device_name or device_ip}'."
                logger.error(error_msg)
                QMessageBox.warning(self, "Advertencia", error_msg)
                return
            
            # Configurar y reproducir el contenido
            logger.info(f"Dispositivo encontrado: {cast.cast_info.friendly_name}")
            cast.wait(timeout=10)  # Esperar a que el dispositivo esté listo
            mc = cast.media_controller
            
            # Intentar reproducir con diferentes formatos si es necesario
            try:
                logger.info(f"Intentando reproducir URL: {url}")
                mc.play_media(url, "video/mp4")  # Formato común para la mayoría de streams
                mc.block_until_active(timeout=10)
                mc.play()
            except Exception as media_err:
                logger.warning(f"Error con formato video/mp4, intentando con application/x-mpegURL: {media_err}")
                try:
                    # Intentar con formato HLS si el anterior falló
                    mc.play_media(url, "application/x-mpegURL")
                    mc.block_until_active(timeout=10)
                    mc.play()
                except Exception as hls_err:
                    # Si ambos fallan, lanzar la excepción original
                    raise media_err
            
            QMessageBox.information(self, "Éxito", f"Transmisión iniciada en {cast.cast_info.friendly_name}.")
            
            # Cerrar el navegador si existe
            if 'browser' in locals() and browser:
                browser.stop_discovery()
                
        except Exception as e:
            logger.error(f"Error al transmitir con pychromecast: {e}")
            QMessageBox.critical(self, "Error", f"Error al transmitir con pychromecast:\n{e}")

def closeEvent(self, event):
    try:
        if hasattr(self, 'current_casts'):
            for cast in self.current_casts:
                if cast:
                    cast.quit_app()
        if self.video_frame:
            self.video_frame.closeEvent(event)
        if self.pip_window:
            self.pip_window.close()
        if hasattr(self, 'verif_thread') and self.verif_thread.isRunning():
            self.verif_thread.quit()
            self.verif_thread.wait()
        VLCInstance.release()
        self.config["favorites"] = list(self.favorites)
        save_config(self.config)
        event.accept()
    except Exception as e:
        logger.error(f"Error al cerrar la aplicación: {e}")
        event.accept()

# --- Ejecución de la aplicación ---
if __name__ == '__main__':
    check_vlc_version()
    app = QApplication(sys.argv)
    app.setStyleSheet(load_stylesheet())
    bienvenida = BienvenidaDialog()
    if bienvenida.exec():
        window = M3UGUI()
        window.show()
        sys.exit(app.exec())
