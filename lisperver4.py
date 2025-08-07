# -*- coding: utf-8 -*-
import sys
import os
import subprocess
import re
import requests
import vlc
import json
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QMessageBox, QScrollArea, QCheckBox, QGroupBox, QListWidget,
    QTabWidget, QDialog, QTextEdit, QListWidgetItem, QFileDialog, QFrame,
    QSlider, QStyle, QMenu, QProgressBar, QGraphicsOpacityEffect
)
from PyQt6.QtGui import QIcon, QAction, QKeySequence, QCursor
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer, QPropertyAnimation, QEasingCurve, QSize, QEventLoop
from concurrent.futures import ThreadPoolExecutor, as_completed

# --- Verificación e instalación de módulos requeridos ---
REQUIRED = ["requests", "PyQt6", "python-vlc", "pychromecast"]
for pkg in REQUIRED:
    try:
        __import__(pkg if pkg != "PyQt6" else "PyQt6.QtWidgets")
    except ImportError:
        print(f"Instalando módulo requerido: {pkg} ...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", pkg])

# --- Configuración de VLC ---
vlc_path = r"C:\Program Files\VideoLAN\VLC"
if not os.path.exists(vlc_path):
    print(f"Error: La ruta de VLC ({vlc_path}) no existe. Instala VLC desde https://www.videolan.org/vlc/.")
    sys.exit(1)
os.environ["PATH"] = vlc_path + os.pathsep + os.environ["PATH"]

# --- Verificación de la versión de VLC ---
def check_vlc_version():
    try:
        import vlc
        version = vlc.libvlc_get_version()
        print(f"VLC Version: {version}")
        return True
    except Exception as e:
        print(f"Error al verificar la versión de VLC: {e}")
        return False

if not check_vlc_version():
    print("No se pudo verificar la versión de VLC. Asegúrate de que VLC esté correctamente instalado.")
    sys.exit(1)

# --- Archivo de configuración para favoritos ---
CONFIG_FILE = "iptv_config.json"

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

# --- Estilo global para la aplicación ---
APP_STYLE = """
QWidget {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #263238, stop:1 #37474f);
    color: #eceff1;
    font-family: 'Roboto', sans-serif;
    font-size: 15px;
}
QLabel, QGroupBox {
    color: #eceff1;
    font-size: 15px;
    background: transparent;
}
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #0288d1, stop:1 #0277bd);
    color: #eceff1;
    border: 1px solid #0288d1;
    border-radius: 15px;
    padding: 8px 18px;
}
QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #039be5, stop:1 #0288d1);
}
QPushButton[objectName="playback_prev_btn"], QPushButton[objectName="playback_rew_btn"],
QPushButton[objectName="playback_play_btn"], QPushButton[objectName="playback_fwd_btn"],
QPushButton[objectName="playback_next_btn"], QPushButton[objectName="playback_pip_btn"],
QPushButton[objectName="playback_cast_btn"], QPushButton[objectName="playback_fullscreen_btn"] {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #0288d1, stop:1 #0277bd);
    border-radius: 20px;
    padding: 0px;
}
QPushButton[objectName="playback_prev_btn"]:hover, QPushButton[objectName="playback_rew_btn"]:hover,
QPushButton[objectName="playback_play_btn"]:hover, QPushButton[objectName="playback_fwd_btn"]:hover,
QPushButton[objectName="playback_next_btn"]:hover, QPushButton[objectName="playback_pip_btn"]:hover,
QPushButton[objectName="playback_cast_btn"]:hover, QPushButton[objectName="playback_fullscreen_btn"]:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #039be5, stop:1 #0288d1);
}
QLineEdit, QTextEdit, QListWidget, QComboBox {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #455a64, stop:1 #546e7a);
    color: #eceff1;
    border: 1px solid #0288d1;
    border-radius: 8px;
    padding: 6px;
}
QListWidget::item:selected {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #0288d1, stop:1 #0277bd);
    color: #eceff1;
}
QTabWidget::pane {
    border: 1px solid #0288d1;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #263238, stop:1 #37474f);
}
QTabBar::tab {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #37474f, stop:1 #455a64);
    border: 1px solid #0288d1;
    border-radius: 8px;
    padding: 5px;
    margin: 2px;
}
QTabBar::tab:selected {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #0288d1, stop:1 #0277bd);
}
QScrollArea {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #263238, stop:1 #37474f);
}
QCheckBox {
    color: #eceff1;
    font-size: 14px;
    background: transparent;
}
QSlider {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #455a64, stop:1 #546e7a);
}
QSlider::handle {
    background: #0288d1;
    border-radius: 8px;
}
QMessageBox, QDialog {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #263238, stop:1 #37474f);
    color: #eceff1;
}
QProgressBar {
    border: 1px solid #0288d1;
    border-radius: 5px;
    text-align: center;
    color: #eceff1;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #0288d1, stop:1 #0277bd);
}
"""

# --- Clase para controles de reproducción ---
class PlayerControls(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background-color: rgba(33, 33, 33, 180); border-radius: 12px;")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)
        # Íconos SVG (ubicados en C:/PYS/Reproductor IPTV/icons/)
        self.prev_btn = QPushButton(objectName="playback_prev_btn")
        self.prev_btn.setIcon(QIcon("icons/skip_previous.svg"))
        self.rew_btn = QPushButton(objectName="playback_rew_btn")
        self.rew_btn.setIcon(QIcon("icons/fast_rewind.svg"))
        self.play_btn = QPushButton(objectName="playback_play_btn")
        self.play_btn.setIcon(QIcon("icons/play_arrow.svg"))
        self.fwd_btn = QPushButton(objectName="playback_fwd_btn")
        self.fwd_btn.setIcon(QIcon("icons/fast_forward.svg"))
        self.next_btn = QPushButton(objectName="playback_next_btn")
        self.next_btn.setIcon(QIcon("icons/skip_next.svg"))
        self.pip_btn = QPushButton(objectName="playback_pip_btn")
        self.pip_btn.setIcon(QIcon("icons/picture_in_picture.svg"))
        self.cast_btn = QPushButton(objectName="playback_cast_btn")
        self.cast_btn.setIcon(QIcon("icons/cast.svg"))
        self.fullscreen_btn = QPushButton(objectName="playback_fullscreen_btn")
        self.fullscreen_btn.setIcon(QIcon("icons/fullscreen.svg"))
        for btn in [self.prev_btn, self.rew_btn, self.play_btn, self.fwd_btn, self.next_btn, self.pip_btn, self.cast_btn, self.fullscreen_btn]:
            btn.setFixedSize(40, 40)
            btn.setIconSize(QSize(24, 24))
            layout.addWidget(btn)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 1000)
        self.time_label = QLabel("00:00 / 00:00")
        self.time_label.setStyleSheet("color: #eceff1; font-size: 12px; background: transparent;")
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(80)
        self.volume_slider.setFixedWidth(100)
        self.volume_slider.setToolTip("Volumen")
        layout.addWidget(self.slider)
        layout.addWidget(self.time_label)
        layout.addWidget(QLabel("🔊", styleSheet="color: #eceff1; background: transparent;"))
        layout.addWidget(self.volume_slider)
        self.setLayout(layout)
        # Animación para controles
        self.opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.opacity_effect)
        self.opacity_effect.setOpacity(1.0)  # Inicialmente visible
        self.opacity_animation = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.opacity_animation.setDuration(500)
        self.opacity_animation.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self.setVisible(True)

    def show_with_animation(self):
        try:
            print("Mostrando controles con animación")  # Depuración
            if not self.isVisible():
                self.setVisible(True)
            self.opacity_animation.stop()  # Detener cualquier animación previa
            self.opacity_animation.setStartValue(self.opacity_effect.opacity())
            self.opacity_animation.setEndValue(1.0)
            self.opacity_animation.start()
        except Exception as e:
            print(f"Error en show_with_animation: {e}")

    def hide_with_animation(self):
        try:
            print("Ocultando controles con animación")  # Depuración
            self.opacity_animation.stop()  # Detener cualquier animación previa
            self.opacity_animation.setStartValue(self.opacity_effect.opacity())
            self.opacity_animation.setEndValue(0.0)
            self.opacity_animation.finished.connect(lambda: self.setVisible(False))
            self.opacity_animation.start()
        except Exception as e:
            print(f"Error en hide_with_animation: {e}")

# --- Clase para ventana PiP ---
class PiPWindow(QWidget):
    closed = pyqtSignal(str, int, int)
    def __init__(self, media_url, controls_callback, channel_list, current_index, volume=80):
        super().__init__()
        self.setWindowTitle("PiP - IPTV")
        self.setGeometry(100, 100, 400, 225)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.vlc_instance = vlc.Instance()
        self.player = self.vlc_instance.media_player_new()
        self.video_frame = QFrame()
        self.video_frame.setStyleSheet("background-color: black;")
        self.controls = PlayerControls(self)
        self.controls.setMaximumHeight(60)
        self.controls.setMinimumHeight(60)
        self.controls.setVisible(True)  # SIEMPRE VISIBLE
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
        self.controls.volume_slider.valueChanged.connect(self.set_volume)
        self.controls.volume_slider.setValue(volume)
        self.set_volume(volume)
        self.slider_timer = QTimer(self)
        self.slider_timer.timeout.connect(self.update_slider)
        self.slider_timer.start(500)
        self.setMouseTracking(True)

    def play_media(self, media_url):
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
        try:
            self.player.play()
        except Exception as e:
            print(f"Error al reproducir en PiPWindow: {e}")
            QMessageBox.critical(self, "Error", f"No se pudo reproducir el canal:\n{e}")

    def toggle_play_pause(self):
        if self.player.is_playing():
            self.player.pause()
            self.controls.play_btn.setIcon(QIcon("icons/play_arrow.svg"))
        else:
            self.player.play()
            self.controls.play_btn.setIcon(QIcon("icons/pause.svg"))

    def seek_position(self, value):
        length = self.player.get_length()
        if length > 0:
            self.player.set_time(int(length * value / 1000))

    def skip(self, seconds):
        self.player.set_time(self.player.get_time() + seconds * 1000)

    def update_slider(self):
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
        self.player.audio_set_volume(value)

    def closeEvent(self, event):
        try:
            self.slider_timer.stop()
            url = self.media_url
            pos = self.player.get_time() if self.player else 0
            vol = self.controls.volume_slider.value()
            if self.player:
                self.player.stop()
                self.player.release()
            if self.vlc_instance:
                self.vlc_instance.release()
            QApplication.processEvents()
            self.closed.emit(url, pos, vol)
            event.accept()
        except Exception as e:
            print(f"Error al cerrar PiPWindow: {e}")
            event.accept()

# --- Clase para diálogo de Chromecast mejorado ---
class DeviceDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Seleccionar Chromecast o Android TV")
        self.setMinimumWidth(400)
        self.selected = None
        self.layout = QVBoxLayout(self)
        self.label = QLabel("Buscando dispositivos en la red...")
        self.list = QListWidget()
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.refresh_btn = QPushButton("🔄 Refrescar")
        self.play_pause_btn = QPushButton("⏯ Controlar")
        self.play_pause_btn.setEnabled(False)
        self.stop_btn = QPushButton("⏹ Detener")
        self.stop_btn.setEnabled(False)
        self.ok_btn = QPushButton("Conectar")
        self.ok_btn.setEnabled(False)
        btn_layout = QHBoxLayout()
        btn_layout.addWidget(self.refresh_btn)
        btn_layout.addWidget(self.play_pause_btn)
        btn_layout.addWidget(self.stop_btn)
        btn_layout.addWidget(self.ok_btn)
        self.layout.addWidget(self.label)
        self.layout.addWidget(self.progress)
        self.layout.addWidget(self.list)
        self.layout.addLayout(btn_layout)
        self.refresh_btn.clicked.connect(self.refresh)
        self.play_pause_btn.clicked.connect(self.toggle_play_pause_cast)
        self.stop_btn.clicked.connect(self.stop_cast)
        self.ok_btn.clicked.connect(self.accept)
        self.list.itemSelectionChanged.connect(self.enable_ok)
        self.chromecasts = []
        self.browser = None
        self.zeroconf = None
        self.current_cast = None
        self.refresh()

    def refresh(self):
        self.label.setText("Buscando dispositivos en la red...")
        self.progress.setVisible(True)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        self.list.clear()
        if self.browser:
            try:
                import pychromecast
                pychromecast.discovery.stop_discovery(self.browser)
            except Exception:
                pass
        if self.zeroconf:
            try:
                self.zeroconf.close()
            except Exception:
                pass
        try:
            from zeroconf import Zeroconf
            import pychromecast
            self.zeroconf = Zeroconf()
            self.chromecasts, self.browser = pychromecast.get_chromecasts(timeout=7)
            if not self.chromecasts:
                self.label.setText("No se encontraron dispositivos. Verifica que estén encendidos y en la misma red.")
            else:
                self.label.setText("Selecciona un dispositivo para transmitir:")
                for cc in self.chromecasts:
                    try:
                        friendly_name = getattr(cc, "name", None) or getattr(cc.device, "friendly_name", None)
                        device_type = getattr(cc.device, "cast_type", "unknown")
                        status = "Conectado" if cc.status else "Desconectado"
                        self.list.addItem(f"{friendly_name} ({device_type}, {status})")
                    except Exception:
                        continue
        except Exception as e:
            self.label.setText(f"Error al buscar dispositivos: {e}")
        finally:
            QApplication.restoreOverrideCursor()
            self.progress.setVisible(False)
        self.ok_btn.setEnabled(False)

    def enable_ok(self):
        selected = bool(self.list.selectedItems())
        self.ok_btn.setEnabled(selected)
        self.play_pause_btn.setEnabled(selected and self.current_cast is not None)
        self.stop_btn.setEnabled(selected and self.current_cast is not None)

    def get_selected(self):
        idx = self.list.currentRow()
        if idx >= 0 and idx < len(self.chromecasts):
            return self.chromecasts[idx]
        return None

    def toggle_play_pause_cast(self):
        if self.current_cast and self.current_cast.media_controller:
            mc = self.current_cast.media_controller
            if mc.status.player_state in ["PLAYING"]:
                mc.pause()
            elif mc.status.player_state in ["PAUSED", "BUFFERING"]:
                mc.play()

    def stop_cast(self):
        if self.current_cast and self.current_cast.media_controller:
            self.current_cast.media_controller.stop()
            self.play_pause_btn.setEnabled(False)
            self.stop_btn.setEnabled(False)

    def accept(self):
        self.selected = self.get_selected()
        super().accept()

    def reject(self):
        super().reject()

    def closeEvent(self, event):
        if self.browser:
            try:
                import pychromecast
                pychromecast.discovery.stop_discovery(self.browser)
            except Exception:
                pass
        if self.zeroconf:
            try:
                self.zeroconf.close()
            except Exception:
                pass
        event.accept()

# --- Clase para el frame de video ---
class VideoFrame(QFrame):
    def __init__(self, parent):
        super().__init__(parent)
        self.setStyleSheet("background-color: black;")
        self.setMouseTracking(True)
        self.vlc_instance = None
        self.player = None
        self.is_fullscreen = False
        self.fullscreen_container = None
        self.controls = None
        try:
            self.vlc_instance = vlc.Instance()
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
                f"Asegúrate de que VLC esté instalado en C:\\Program Files\\VideoLAN\\VLC y sea compatible con Python 3.13.2.\n"
                f"Posibles causas:\n"
                f"- VLC no instalado: Descarga desde https://www.videolan.org/vlc/.\n"
                f"- Arquitectura incompatible: Usa VLC 64-bit para Python 64-bit o VLC 32-bit para Python 32-bit.\n"
                f"- Antivirus: Añade C:\\Program Files\\VideoLAN\\VLC como excepción."
            )
            QMessageBox.critical(self, "Error", error_msg)
            self.player = None

    def play_media(self, media_url, pos=0):
        if not self.player:
            return
        try:
            if self.player.is_playing():
                self.player.stop()
            self._media = self.vlc_instance.media_new(media_url)
            self.player.set_media(self._media)
            if sys.platform == "win32":
                self.player.set_hwnd(self.winId() if not self.is_fullscreen else self.fullscreen_container.winId())
            elif sys.platform.startswith("linux"):
                self.player.set_xwindow(self.winId() if not self.is_fullscreen else self.fullscreen_container.winId())
            elif sys.platform == "darwin":
                self.player.set_nsobject(int(self.winId() if not self.is_fullscreen else self.fullscreen_container.winId()))
            self.player.play()
            if pos > 0:
                QTimer.singleShot(500, lambda: self.player.set_time(pos))
            QTimer.singleShot(1000, self.show_tracks)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo reproducir el canal:\n{e}")

    def toggle_play_pause(self):
        if self.player:
            try:
                if self.player.is_playing():
                    self.player.pause()
                    if self.controls:
                        self.controls.play_btn.setIcon(QIcon("icons/play_arrow.svg"))
                else:
                    self.player.play()
                    if self.controls:
                        self.controls.play_btn.setIcon(QIcon("icons/pause.svg"))
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo pausar/reanudar:\n{e}")

    def stop(self):
        if self.player:
            try:
                self.player.stop()
                if self.controls:
                    self.controls.play_btn.setIcon(QIcon("icons/play_arrow.svg"))
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo detener:\n{e}")

    def set_volume(self, value):
        if self.player:
            try:
                self.player.audio_set_volume(value)
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo ajustar el volumen:\n{e}")

    def seek_position(self, value):
        if self.player:
            length = self.player.get_length()
            if length > 0:
                try:
                    self.player.set_time(int(length * value / 1000))
                except Exception as e:
                    QMessageBox.critical(self, "Error", f"No se pudo buscar posición:\n{e}")

    def skip(self, seconds):
        if self.player:
            try:
                self.player.set_time(self.player.get_time() + seconds * 1000)
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo avanzar/retroceder:\n{e}")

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
            QMessageBox.critical(self, "Error", f"No se pudieron cargar subtítulos/audio:\n{e}")

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_fullscreen()
        super().mouseDoubleClickEvent(event)

    def toggle_fullscreen(self):
        if not self.player:
            return
        try:
            if not self.is_fullscreen:
                self.is_fullscreen = True
                self.controls = self.parent().findChild(PlayerControls)
                if not self.controls:
                    raise ValueError("No se encontraron controles de reproducción")
                self.original_parent = self.parent()
                self.original_layout = self.original_parent.layout()
                self.original_index = self.original_layout.indexOf(self)
                self.fullscreen_container = QWidget()
                self.fullscreen_container.setMouseTracking(True)
                self.fullscreen_container.setStyleSheet("background-color: black;")
                self.fullscreen_layout = QVBoxLayout(self.fullscreen_container)
                self.fullscreen_layout.setContentsMargins(0, 0, 0, 0)
                self.fullscreen_layout.setSpacing(0)
                self.setParent(self.fullscreen_container)
                self.controls.setParent(self.fullscreen_container)
                self.fullscreen_layout.addWidget(self)
                self.fullscreen_layout.addWidget(self.controls)
                if sys.platform == "win32":
                    self.player.set_hwnd(self.fullscreen_container.winId())
                elif sys.platform.startswith("linux"):
                    self.player.set_xwindow(self.fullscreen_container.winId())
                elif sys.platform == "darwin":
                    self.player.set_nsobject(int(self.fullscreen_container.winId()))
                self.fullscreen_container.showFullScreen()
                self.controls.setVisible(True)
                self.controls.fullscreen_btn.setIcon(QIcon("icons/fullscreen_exit.svg"))
                QApplication.processEvents()
            else:
                self.is_fullscreen = False
                self.fullscreen_layout.removeWidget(self)
                self.fullscreen_layout.removeWidget(self.controls)
                self.setParent(self.original_parent)
                self.controls.setParent(self.original_parent)
                self.original_layout.insertWidget(self.original_index, self)
                self.original_layout.insertWidget(self.original_index + 1, self.controls)
                if sys.platform == "win32":
                    self.player.set_hwnd(self.winId())
                elif sys.platform.startswith("linux"):
                    self.player.set_xwindow(self.winId())
                elif sys.platform == "darwin":
                    self.player.set_nsobject(int(self.winId()))
                self.fullscreen_container.close()
                self.fullscreen_container.deleteLater()
                self.fullscreen_container = None
                self.controls.setVisible(True)
                self.controls.fullscreen_btn.setIcon(QIcon("icons/fullscreen.svg"))
                QApplication.processEvents()
        except Exception as e:
            print(f"Error en toggle_fullscreen: {e}")
            QMessageBox.critical(self, "Error", f"No se pudo cambiar a pantalla completa:\n{e}")

    def closeEvent(self, event):
        try:
            if self.player:
                self.player.stop()
                self.player.release()
            if self.vlc_instance:
                self.vlc_instance.release()
            QApplication.processEvents()
            event.accept()
        except Exception as e:
            print(f"Error al cerrar VideoFrame: {e}")
            event.accept()

# --- Funciones de parseo M3U ---
group_title_pattern = re.compile(r'group-title="([^"]+)"')

def descargar_m3u(url):
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Referer': 'https://micaplay.net',
        'Accept': '*/*'
    }
    try:
        resp = requests.get(url, timeout=30, headers=headers)
        resp.raise_for_status()
        return resp.text
    except Exception as e:
        return f"ERROR: {e}"

def parsear_m3u_completo(contenido_m3u):
    canales = []
    lineas = contenido_m3u.splitlines()
    extinf_pattern = re.compile(r'#EXTINF:(-?\d+)\s*(.*?),(.*)')
    current_channel_info = {}
    for i in range(len(lineas)):
        linea = lineas[i].strip()
        if linea.startswith('#EXTINF:'):
            match = extinf_pattern.match(linea)
            if match:
                duration, attributes_str, name_part = match.groups()
                current_channel_info = {
                    'duration': duration,
                    'name': name_part.strip(),
                    'group': 'Otros',
                    'attributes': {}
                }
                group_match = group_title_pattern.search(attributes_str)
                if group_match:
                    current_channel_info['group'] = group_match.group(1).strip()
                if current_channel_info['group'] == 'Otros':
                    group_match_in_name_part = group_title_pattern.search(name_part)
                    if group_match_in_name_part:
                        current_channel_info['group'] = group_match_in_name_part.group(1).strip()
                        current_channel_info['name'] = re.sub(group_title_pattern, '', name_part).replace('","', '').strip()
                attr_pairs = re.findall(r'(\w+?)="([^"]*)"', attributes_str)
                for key, value in attr_pairs:
                    if key != 'group-title':
                        current_channel_info['attributes'][key] = value
        elif linea and not linea.startswith('#'):
            if current_channel_info:
                current_channel_info['url'] = linea
                canales.append(current_channel_info)
                current_channel_info = {}
    return canales

def generar_m3u_filtrado(canales_filtrados):
    contenido_nuevo_m3u = "#EXTM3U\n"
    for canal in canales_filtrados:
        extinf_line = f"#EXTINF:{canal['duration']}"
        if canal['group'] and canal['group'] != 'Otros':
            extinf_line += f' group-title="{canal["group"]}"'
        for attr_key, attr_value in canal['attributes'].items():
            if attr_key != 'group-title':
                extinf_line += f' {attr_key}="{attr_value}"'
        extinf_line += f',{canal["name"]}\n'
        contenido_nuevo_m3u += extinf_line
        contenido_nuevo_m3u += f"{canal['url']}\n"
    return contenido_nuevo_m3u

def generar_txt(canales_filtrados):
    return "\n".join(f"{canal['name']} - {canal['url']}" for canal in canales_filtrados)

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
        def check_channel(canal):
            try:
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                    'Referer': 'https://micaplay.net',
                    'Accept': '*/*'
                }
                resp = requests.head(canal['url'], timeout=5, headers=headers)
                if resp.status_code == 200:
                    return canal
            except Exception:
                return None
        with ThreadPoolExecutor(max_workers=20) as executor:
            futures = [executor.submit(check_channel, canal) for canal in self.canales]
            for future in as_completed(futures):
                result = future.result()
                if result:
                    activos.append(result)
        self.finished.emit(activos)

# --- Diálogo de bienvenida ---
class BienvenidaDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Bienvenido al Laboratorio Python")
        self.setFixedSize(500, 340)
        layout = QVBoxLayout(self)
        label = QLabel("¡Bienvenido al Laboratorio Python!")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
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
        layout.addWidget(textedit)
        founders = QLabel("Fundadores: Percia, Charly, Cesar y Paula")
        founders.setAlignment(Qt.AlignmentFlag.AlignCenter)
        founders.setStyleSheet("color: #0288d1; font-weight: bold; font-size: 14px; background: transparent;")
        layout.addWidget(founders)
        btn = QPushButton("Comenzar")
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
        self.setWindowTitle("Laboratorio Python - Lista M3U Personalizada | Charly")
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
        self.setStyleSheet(APP_STYLE)

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(10, 10, 10, 10)
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        # --- PESTAÑA 1: Selección de grupos ---
        tab1 = QWidget()
        tab1_layout = QVBoxLayout(tab1)
        tab1_layout.setSpacing(8)
        url_layout = QHBoxLayout()
        url_label = QLabel("URL de la Lista M3U Plus:")
        self.url_entry = QLineEdit()
        self.url_entry.setPlaceholderText("http://tu_lista.m3u")
        self.load_button = QPushButton("Cargar Grupos")
        self.load_button.clicked.connect(self.load_groups)
        url_layout.addWidget(url_label)
        url_layout.addWidget(self.url_entry)
        url_layout.addWidget(self.load_button)
        tab1_layout.addLayout(url_layout)

        self.groups_box = QGroupBox("Selecciona los grupos de canales:")
        groups_layout = QVBoxLayout()
        self.groups_scroll = QScrollArea()
        self.groups_scroll.setWidgetResizable(True)
        self.groups_widget = QWidget()
        self.groups_layout = QVBoxLayout(self.groups_widget)
        self.groups_scroll.setWidget(self.groups_widget)
        self.groups_scroll.setMinimumHeight(180)
        self.groups_scroll.setMaximumHeight(220)
        groups_layout.addWidget(self.groups_scroll)
        self.groups_box.setLayout(groups_layout)
        tab1_layout.addWidget(self.groups_box)

        self.next1_button = QPushButton("Siguiente")
        self.next1_button.clicked.connect(self.go_to_channels_tab)
        self.next1_button.setEnabled(False)
        tab1_layout.addWidget(self.next1_button)
        self.tabs.addTab(tab1, "1. Grupos")

        # --- PESTAÑA 2: Selección de canales ---
        tab2 = QWidget()
        tab2_layout = QVBoxLayout(tab2)
        tab2_layout.setSpacing(8)
        self.groups_list = QListWidget()
        self.groups_list.setToolTip("Haz clic en un grupo para ver sus canales")
        self.groups_list.itemClicked.connect(self.show_group_channels)
        tab2_layout.addWidget(QLabel("Grupos seleccionados:"))
        tab2_layout.addWidget(self.groups_list)

        tab2_layout.addWidget(QLabel("Canales del grupo seleccionado:"))
        self.channel_search = QLineEdit()
        self.channel_search.setPlaceholderText("Buscar canal...")
        self.channel_search.textChanged.connect(self.filter_channels_list)
        tab2_layout.addWidget(self.channel_search)

        btns_layout = QHBoxLayout()
        self.btn_sel_all = QPushButton("Seleccionar visibles")
        self.btn_unsel_all = QPushButton("Deseleccionar visibles")
        btns_layout.addWidget(self.btn_sel_all)
        btns_layout.addWidget(self.btn_unsel_all)
        tab2_layout.addLayout(btns_layout)
        self.btn_sel_all.clicked.connect(self.select_all_visible_channels)
        self.btn_unsel_all.clicked.connect(self.unselect_all_visible_channels)

        self.channels_listwidget = QListWidget()
        self.channels_listwidget.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.channels_listwidget.itemChanged.connect(self.update_channel_selection_from_listwidget)
        tab2_layout.addWidget(self.channels_listwidget)

        self.next2_button = QPushButton("Siguiente")
        self.next2_button.clicked.connect(self.go_to_verification_tab)
        tab2_layout.addWidget(self.next2_button)
        self.tabs.addTab(tab2, "2. Canales")

        # --- PESTAÑA 3: Verificación de canales activos ---
        tab3 = QWidget()
        tab3_layout = QVBoxLayout(tab3)
        tab3_layout.setSpacing(8)
        self.verif_label = QLabel("Haz clic en 'Verificar canales activos' para comprobar el estado de los canales seleccionados.")
        tab3_layout.addWidget(self.verif_label)
        self.verif_button = QPushButton("Verificar canales activos")
        self.verif_button.clicked.connect(self.verificar_canales_activos)
        tab3_layout.addWidget(self.verif_button)
        self.verif_list = QListWidget()
        tab3_layout.addWidget(self.verif_list)
        self.next3_button = QPushButton("Siguiente")
        self.next3_button.clicked.connect(self.go_to_save_tab)
        self.next3_button.setEnabled(False)
        tab3_layout.addWidget(self.next3_button)
        self.tabs.addTab(tab3, "3. Verificar")

        # --- PESTAÑA 4: Guardar canales activos ---
        tab4 = QWidget()
        tab4_layout = QVBoxLayout(tab4)
        tab4_layout.setSpacing(8)
        tab4_layout.addWidget(QLabel("Canales activos listos para guardar:"))
        self.save_list = QListWidget()
        tab4_layout.addWidget(self.save_list)
        save_layout = QHBoxLayout()
        self.save_path_entry = QLineEdit()
        self.save_path_entry.setPlaceholderText("nombre_de_tu_lista")
        self.save_path_entry.setText("mi_lista_personalizada")
        self.save_button_m3u = QPushButton("Guardar M3U")
        self.save_button_txt = QPushButton("Guardar TXT")
        self.save_button_m3u.clicked.connect(self.save_filtered_list_m3u)
        self.save_button_txt.clicked.connect(self.save_filtered_list_txt)
        save_layout.addWidget(QLabel("Nombre de archivo:"))
        save_layout.addWidget(self.save_path_entry)
        save_layout.addWidget(self.save_button_m3u)
        save_layout.addWidget(self.save_button_txt)
        tab4_layout.addLayout(save_layout)
        self.tabs.addTab(tab4, "4. Guardar")

        # --- PESTAÑA 5: Reproducir lista M3U ---
        tab5 = QWidget()
        tab5_layout = QVBoxLayout(tab5)
        tab5_layout.setSpacing(8)
        tab5_layout.addWidget(QLabel("Reproducir lista M3U personalizada:"))

        self.playback_file_entry = QLineEdit()
        self.playback_file_entry.setPlaceholderText("Selecciona el archivo M3U a reproducir")
        tab5_layout.addWidget(self.playback_file_entry)

        self.playback_browse_btn = QPushButton("Buscar Archivo")
        self.playback_browse_btn.clicked.connect(self.playback_browse_file)
        tab5_layout.addWidget(self.playback_browse_btn)

        self.playback_load_btn = QPushButton("Cargar Lista")
        self.playback_load_btn.clicked.connect(self.playback_load_list)
        tab5_layout.addWidget(self.playback_load_btn)

        self.playback_list = QListWidget()
        self.playback_list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.playback_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.playback_list.customContextMenuRequested.connect(self.show_context_menu)
        tab5_layout.addWidget(self.playback_list)

        # Área de video
        self.video_frame = VideoFrame(self)
        self.video_frame.setMinimumHeight(300)
        tab5_layout.addWidget(self.video_frame)

        # Controles de reproducción
        self.controls = PlayerControls(self)
        self.controls.setMaximumHeight(60)
        self.controls.setMinimumHeight(60)
        self.controls.play_btn.clicked.connect(self.playback_play_channel)
        self.controls.slider.sliderMoved.connect(self.video_frame.seek_position)
        self.controls.prev_btn.clicked.connect(self.playback_previous_channel)
        self.controls.next_btn.clicked.connect(self.playback_next_channel)
        self.controls.rew_btn.clicked.connect(lambda: self.video_frame.skip(-10))
        self.controls.fwd_btn.clicked.connect(lambda: self.video_frame.skip(10))
        self.controls.volume_slider.valueChanged.connect(self.video_frame.set_volume)
        self.controls.pip_btn.clicked.connect(self.open_pip)
        self.controls.cast_btn.clicked.connect(self.cast_to_chromecast)
        self.controls.fullscreen_btn.clicked.connect(self.video_frame.toggle_fullscreen)
        tab5_layout.addWidget(self.controls)

        # Temporizador para actualizar el slider
        self.slider_timer = QTimer(self)
        self.slider_timer.timeout.connect(self.update_slider)
        self.slider_timer.start(500)

        # Atajos de teclado
        self.shortcut_play = QAction(self)
        self.shortcut_play.setShortcut(QKeySequence("Space"))
        self.shortcut_play.triggered.connect(self.playback_play_channel)
        self.addAction(self.shortcut_play)

        self.shortcut_full = QAction(self)
        self.shortcut_full.setShortcut(QKeySequence("F"))
        self.shortcut_full.triggered.connect(self.video_frame.toggle_fullscreen)
        self.addAction(self.shortcut_full)

        self.shortcut_next = QAction(self)
        self.shortcut_next.setShortcut(QKeySequence("N"))
        self.shortcut_next.triggered.connect(self.playback_next_channel)
        self.addAction(self.shortcut_next)

        self.shortcut_prev = QAction(self)
        self.shortcut_prev.setShortcut(QKeySequence("P"))
        self.shortcut_prev.triggered.connect(self.playback_previous_channel)
        self.addAction(self.shortcut_prev)

        self.shortcut_volup = QAction(self)
        self.shortcut_volup.setShortcut(QKeySequence("Up"))
        self.shortcut_volup.triggered.connect(lambda: self.controls.volume_slider.setValue(min(100, self.controls.volume_slider.value() + 5)))
        self.addAction(self.shortcut_volup)

        self.shortcut_voldown = QAction(self)
        self.shortcut_voldown.setShortcut(QKeySequence("Down"))
        self.shortcut_voldown.triggered.connect(lambda: self.controls.volume_slider.setValue(max(0, self.controls.volume_slider.value() - 5)))
        self.addAction(self.shortcut_voldown)

        self.shortcut_rew = QAction(self)
        self.shortcut_rew.setShortcut(QKeySequence("Left"))
        self.shortcut_rew.triggered.connect(lambda: self.video_frame.skip(-10))
        self.addAction(self.shortcut_rew)

        self.shortcut_fwd = QAction(self)
        self.shortcut_fwd.setShortcut(QKeySequence("Right"))
        self.shortcut_fwd.triggered.connect(lambda: self.video_frame.skip(10))
        self.addAction(self.shortcut_fwd)

        tab5_layout.addWidget(QLabel("Diseño Gráfico y Mod by Charly", alignment=Qt.AlignmentFlag.AlignCenter, styleSheet="color: #78909c; font-size: 12px;"))

        self.tabs.addTab(tab5, "5. Reproducir")

        self.tabs.setTabEnabled(1, False)
        self.tabs.setTabEnabled(2, False)
        self.tabs.setTabEnabled(3, False)
        self.tabs.setTabEnabled(4, True)

    def load_groups(self):
        url = self.url_entry.text().strip()
        if not url:
            QMessageBox.warning(self, "Error", "Por favor, ingresa una URL válida.")
            return
        self.load_button.setEnabled(False)
        self.groups_layout_parent_clear()
        self.group_checkboxes = {}
        self.canales = []
        self.unique_groups = []
        self.selected_groups = set()
        self.selected_channels_by_group = {}
        self.groups_box.setTitle("Cargando grupos...")
        self.descargar_thread = DescargarThread(url)
        self.descargar_thread.finished.connect(self.on_groups_loaded)
        self.descargar_thread.start()

    def on_groups_loaded(self, content):
        self.groups_box.setTitle("Selecciona los grupos de canales:")
        if content.startswith("ERROR:"):
            QMessageBox.critical(self, "Error", content)
            self.load_button.setEnabled(True)
            return
        self.canales = parsear_m3u_completo(content)
        self.unique_groups = sorted(list(set(canal['group'] for canal in self.canales)))
        self.groups_layout_parent_clear()
        self.group_checkboxes = {}
        for group in self.unique_groups:
            checkbox = QCheckBox(group)
            checkbox.stateChanged.connect(self.update_selected_groups)
            self.groups_layout.addWidget(checkbox)
            self.group_checkboxes[group] = checkbox
        self.load_button.setEnabled(True)
        self.next1_button.setEnabled(False)

    def groups_layout_parent_clear(self):
        for i in reversed(range(self.groups_layout.count())):
            widget = self.groups_layout.itemAt(i).widget()
            if widget:
                widget.deleteLater()

    def update_selected_groups(self):
        self.selected_groups = set(group for group, cb in self.group_checkboxes.items() if cb.isChecked())
        self.next1_button.setEnabled(bool(self.selected_groups))

    def go_to_channels_tab(self):
        self.groups_list.clear()
        for group in sorted(self.selected_groups):
            self.groups_list.addItem(group)
        self.selected_channels_by_group = {g: set() for g in self.selected_groups}
        self.channels_listwidget.clear()
        self.channel_search.setText("")
        self.tabs.setTabEnabled(1, True)
        self.tabs.setCurrentIndex(1)

    def show_group_channels(self, item):
        if not item:
            self.channels_listwidget.clear()
            self.current_group_showing = None
            return
        group_name = item.text()
        if self.current_group_showing == group_name:
            return
        self.current_group_showing = group_name
        self.channels_listwidget.blockSignals(True)
        self.channels_listwidget.clear()
        canales = [c for c in self.canales if c['group'] == group_name]
        self.selected_channels_by_group.setdefault(group_name, set())
        for canal in canales:
            lw_item = QListWidgetItem(canal['name'])
            lw_item.setFlags(
                lw_item.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled
            )
            lw_item.setCheckState(
                Qt.CheckState.Checked if canal['name'] in self.selected_channels_by_group[group_name]
                else Qt.CheckState.Unchecked
            )
            self.channels_listwidget.addItem(lw_item)
        self.channels_listwidget.blockSignals(False)
        self.filter_channels_list()

    def filter_channels_list(self):
        filtro = self.channel_search.text().lower()
        for i in range(self.channels_listwidget.count()):
            item = self.channels_listwidget.item(i)
            item.setHidden(filtro not in item.text().lower())

    def update_channel_selection_from_listwidget(self, item):
        group = self.current_group_showing
        if not group:
            return
        name = item.text()
        if item.checkState() == Qt.CheckState.Checked:
            self.selected_channels_by_group.setdefault(group, set()).add(name)
        else:
            self.selected_channels_by_group.setdefault(group, set()).discard(name)

    def select_all_visible_channels(self):
        group = self.current_group_showing
        if not group:
            return
        self.channels_listwidget.blockSignals(True)
        for i in range(self.channels_listwidget.count()):
            item = self.channels_listwidget.item(i)
            if not item.isHidden():
                item.setCheckState(Qt.CheckState.Checked)
                self.selected_channels_by_group.setdefault(group, set()).add(item.text())
        self.channels_listwidget.blockSignals(False)

    def unselect_all_visible_channels(self):
        group = self.current_group_showing
        if not group:
            return
        self.channels_listwidget.blockSignals(True)
        for i in range(self.channels_listwidget.count()):
            item = self.channels_listwidget.item(i)
            if not item.isHidden():
                item.setCheckState(Qt.CheckState.Unchecked)
                self.selected_channels_by_group.setdefault(group, set()).discard(item.text())
        self.channels_listwidget.blockSignals(False)

    def go_to_verification_tab(self):
        self.filtered_canales = []
        for group, selected_names in self.selected_channels_by_group.items():
            self.filtered_canales.extend([c for c in self.canales if c['group'] == group and c['name'] in selected_names])
        if not self.filtered_canales:
            QMessageBox.warning(self, "Advertencia", "No hay canales seleccionados.")
            return
        self.verif_list.clear()
        for canal in self.filtered_canales:
            self.verif_list.addItem(f"{canal['group']} - {canal['name']}")
        self.verif_label.setText("Haz clic en 'Verificar canales activos' para comprobar el estado de los canales seleccionados.")
        self.next3_button.setEnabled(False)
        self.tabs.setTabEnabled(2, True)
        self.tabs.setCurrentIndex(2)

    def verificar_canales_activos(self):
        self.verif_label.setText("Verificando canales activos, por favor espera...")
        self.verif_button.setEnabled(False)
        self.verif_thread = VerificarCanalesThread(self.filtered_canales)
        self.verif_thread.finished.connect(self.on_verificacion_finalizada)
        self.verif_thread.start()

    def on_verificacion_finalizada(self, activos):
        self.activos_canales = activos
        self.verif_list.clear()
        for canal in self.filtered_canales:
            estado = "✅" if canal in self.activos_canales else "❌"
            self.verif_list.addItem(f"{estado} {canal['group']} - {canal['name']}")
        self.verif_label.setText(f"Canales activos: {len(self.activos_canales)} / {len(self.filtered_canales)}")
        self.verif_button.setEnabled(True)
        self.next3_button.setEnabled(bool(self.activos_canales))

    def go_to_save_tab(self):
        self.save_list.clear()
        for canal in self.activos_canales:
            self.save_list.addItem(f"{canal['group']} - {canal['name']}")
        self.tabs.setTabEnabled(3, True)
        self.tabs.setCurrentIndex(3)

    def save_filtered_list_m3u(self):
        filename = self.save_path_entry.text().strip()
        if not filename:
            QMessageBox.critical(self, "Error", "Por favor, especifica un nombre de archivo.")
            return
        if not filename.lower().endswith(".m3u"):
            filename += ".m3u"
        output_path = os.path.join(self.m3u_dir, filename)
        try:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(generar_m3u_filtrado(self.activos_canales))
            QMessageBox.information(self, "Éxito", f"Tu lista M3U ha sido guardada exitosamente en:\n{output_path}")
            self.playback_file_entry.setText(output_path)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error al guardar el archivo:\n{e}")

    def save_filtered_list_txt(self):
        filename = self.save_path_entry.text().strip()
        if not filename:
            QMessageBox.critical(self, "Error", "Por favor, especifica un nombre de archivo.")
            return
        if not filename.lower().endswith(".txt"):
            filename += ".txt"
        output_path = os.path.join(self.m3u_dir, filename)
        try:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(generar_txt(self.activos_canales))
            QMessageBox.information(self, "Éxito", f"Tu lista TXT ha sido guardada exitosamente en:\n{output_path}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error al guardar el archivo:\n{e}")

    def playback_browse_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Seleccionar archivo M3U", self.m3u_dir, "Archivos M3U (*.m3u);;Todos los archivos (*)")
        if file_path:
            self.playback_file_entry.setText(file_path)
            self.playback_load_list()

    def playback_load_list(self):
        file_path = self.playback_file_entry.text().strip()
        if not file_path or not os.path.exists(file_path):
            QMessageBox.warning(self, "Error", "Por favor, selecciona un archivo M3U válido.")
            return
        self.playback_load_btn.setEnabled(False)
        progress = QProgressBar(self)
        progress.setRange(0, 0)
        self.playback_load_btn.parent().layout().insertWidget(self.playback_load_btn.parent().layout().indexOf(self.playback_load_btn) + 1, progress)
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                m3u_content = f.read()
            self.playback_canales = parsear_m3u_completo(m3u_content)
            self.playback_canales = sorted(self.playback_canales, key=lambda x: x['name'].lower())
            if not self.playback_canales:
                QMessageBox.warning(self, "Advertencia", "El archivo M3U no contiene canales válidos.")
                progress.setParent(None)
                self.playback_load_btn.setEnabled(True)
                return
            msg = QMessageBox()
            msg.setWindowTitle("Verificar Canales")
            msg.setText("¿Deseas verificar los canales activos de esta lista antes de reproducir?")
            msg.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            msg.setDefaultButton(QMessageBox.StandardButton.Yes)
            if msg.exec() == QMessageBox.StandardButton.Yes:
                self.playback_verified = True
                self.playback_list.clear()
                self.verif_thread = VerificarCanalesThread(self.playback_canales)
                self.verif_thread.finished.connect(lambda activos: self.on_playback_verification_finished(activos, progress))
                self.verif_thread.start()
            else:
                self.playback_verified = False
                self.playback_list.clear()
                for canal in self.playback_canales:
                    text = f"⭐ {canal['group']} - {canal['name']}" if canal['url'] in self.favorites else f"{canal['group']} - {canal['name']}"
                    self.playback_list.addItem(text)
                self.controls.prev_btn.setEnabled(bool(self.playback_canales))
                self.controls.next_btn.setEnabled(bool(self.playback_canales))
                self.controls.pip_btn.setEnabled(bool(self.playback_canales))
                self.controls.cast_btn.setEnabled(bool(self.playback_canales))
                self.controls.fullscreen_btn.setEnabled(bool(self.playback_canales))
                progress.setParent(None)
                self.playback_load_btn.setEnabled(True)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error al cargar el archivo M3U:\n{e}")
            progress.setParent(None)
            self.playback_load_btn.setEnabled(True)

    def on_playback_verification_finished(self, activos, progress):
        self.playback_list.clear()
        self.playback_canales_all = self.playback_canales
        self.playback_canales = activos
        for canal in self.playback_canales:
            text = f"✅ ⭐ {canal['group']} - {canal['name']}" if canal['url'] in self.favorites else f"✅ {canal['group']} - {canal['name']}"
            self.playback_list.addItem(text)
        QMessageBox.information(self, "Verificación Completada", 
                                f"Canales activos: {len(self.playback_canales)} / {len(self.playback_canales_all)}")
        self.playback_load_btn.setEnabled(True)
        self.controls.prev_btn.setEnabled(bool(self.playback_canales))
        self.controls.pip_btn.setEnabled(bool(self.playback_canales))
        self.controls.cast_btn.setEnabled(bool(self.playback_canales))
        self.controls.fullscreen_btn.setEnabled(bool(self.playback_canales))
        progress.setParent(None)

    def show_context_menu(self, position):
        item = self.playback_list.itemAt(position)
        if item:
            url = self.playback_canales[self.playback_list.row(item)]['url']
            menu = QMenu(self)
            if url in self.favorites:
                act = QAction("Quitar de Favoritos", self)
                act.triggered.connect(lambda: self.toggle_favorite(url, False))
            else:
                act = QAction("Agregar a Favoritos", self)
                act.triggered.connect(lambda: self.toggle_favorite(url, True))
            menu.addAction(act)
            menu.exec(self.playback_list.mapToGlobal(position))

    def toggle_favorite(self, url, add=True):
        if add:
            self.favorites.add(url)
        else:
            self.favorites.discard(url)
        self.config["favorites"] = list(self.favorites)
        save_config(self.config)
        self.playback_list.clear()
        for canal in self.playback_canales:
            text = f"✅ ⭐ {canal['group']} - {canal['name']}" if canal['url'] in self.favorites and self.playback_verified else \
                   f"⭐ {canal['group']} - {canal['name']}" if canal['url'] in self.favorites else \
                   f"✅ {canal['group']} - {canal['name']}" if self.playback_verified else \
                   f"{canal['group']} - {canal['name']}"
            self.playback_list.addItem(text)

    def playback_play_channel(self):
        if not self.video_frame.player:
            error_msg = (
                f"No se pudo inicializar VLC.\n"
                f"Asegúrate de que VLC esté instalado en C:\\Program Files\\VideoLAN\\VLC y sea compatible con Python 3.13.2.\n"
                f"Posibles causas:\n"
                f"- VLC no instalado: Descarga desde https://www.videolan.org/vlc/.\n"
                f"- Arquitectura incompatible: Usa VLC 64-bit para Python 64-bit o VLC 32-bit para Python 32-bit.\n"
                f"- Antivirus: Añade C:\\Program Files\\VideoLAN\\VLC como excepción."
            )
            QMessageBox.critical(self, "Error", error_msg)
            return
        selected_items = self.playback_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Advertencia", "Por favor, selecciona un canal para reproducir.")
            return
        selected_index = self.playback_list.row(selected_items[0])
        if self.playback_verified:
            if selected_index >= len(self.playback_canales):
                QMessageBox.warning(self, "Advertencia", "Índice de canal inválido.")
                return
            canal = self.playback_canales[selected_index]
        else:
            if selected_index >= len(self.playback_canales):
                QMessageBox.warning(self, "Advertencia", "Índice de canal inválido.")
                return
            canal = self.playback_canales[selected_index]

        # Si ya está en el canal actual, solo pausar/reanudar
        if self.current_index == selected_index and self.current_channel_url == canal['url']:
            if self.video_frame.player.is_playing():
                self.video_frame.player.pause()
                self.controls.play_btn.setIcon(QIcon("icons/play_arrow.svg"))
            else:
                self.video_frame.player.play()
                self.controls.play_btn.setIcon(QIcon("icons/pause.svg"))
            return

        # Si cambió el canal, sí llama a play_media
        self.current_index = selected_index
        self.current_channel_url = canal['url']
        try:
            self.video_frame.play_media(self.current_channel_url)
            self.controls.play_btn.setIcon(QIcon("icons/pause.svg"))
            self.controls.rew_btn.setEnabled(True)
            self.controls.fwd_btn.setEnabled(True)
            self.controls.prev_btn.setEnabled(True)
            self.controls.next_btn.setEnabled(True)
            self.controls.pip_btn.setEnabled(True)
            self.controls.cast_btn.setEnabled(True)
            self.controls.fullscreen_btn.setEnabled(True)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo reproducir el canal {canal['name']}:\n{e}")

    def update_slider(self):
        if self.video_frame.player:
            length = self.video_frame.player.get_length()
            if length > 0:
                pos = self.video_frame.player.get_time() / length
                self.controls.slider.blockSignals(True)
                self.controls.slider.setValue(int(pos * 1000))
                self.controls.slider.blockSignals(False)
                current_time = self.video_frame.player.get_time() // 1000
                total_time = length // 1000
                self.controls.time_label.setText(f"{current_time//60:02d}:{current_time%60:02d} / {total_time//60:02d}:{total_time%60:02d}")
            else:
                self.controls.slider.setValue(0)
                self.controls.time_label.setText("00:00 / 00:00")

    def playback_previous_channel(self):
        if not self.playback_canales or self.current_index <= 0:
            return
        self.current_index -= 1
        self.playback_list.setCurrentRow(self.current_index)
        self.playback_play_channel()

    def playback_next_channel(self):
        if not self.playback_canales or self.current_index >= len(self.playback_canales) - 1:
            return
        self.current_index += 1
        self.playback_list.setCurrentRow(self.current_index)
        self.playback_play_channel()

    def open_pip(self):
        if self.current_channel_url:
            if self.video_frame.player and self.video_frame.player.is_playing():
                self.video_frame.player.pause()
            if self.pip_window is None or not self.pip_window.isVisible():
                pos = self.video_frame.player.get_time() if self.video_frame.player else 0
                vol = self.controls.volume_slider.value()
                self.pip_window = PiPWindow(self.current_channel_url, self.pip_controls_callback, self.playback_canales, self.current_index, vol)
                self.pip_window.closed.connect(self.on_pip_closed)
                self.pip_window.show()

    def pip_controls_callback(self, action, pip_window):
        if action == "prev":
            if self.current_index > 0:
                self.current_index -= 1
                pip_window.current_index = self.current_index
                pip_window.media_url = self.playback_canales[self.current_index]['url']
                pip_window.play_media(pip_window.media_url)
        elif action == "next":
            if self.current_index < len(self.playback_canales) - 1:
                self.current_index += 1
                pip_window.current_index = self.current_index
                pip_window.media_url = self.playback_canales[self.current_index]['url']
                pip_window.play_media(pip_window.media_url)

    def on_pip_closed(self, url, pos, vol):
        self.current_channel_url = url
        # Solo mueve el tiempo y el volumen, no recargues el canal
        if self.video_frame.player:
            self.video_frame.player.set_time(pos)
            self.video_frame.player.audio_set_volume(vol)
            if not self.video_frame.player.is_playing():
                self.video_frame.player.play()
        self.pip_window = None

    def cast_to_chromecast(self):
        if not self.current_channel_url:
            QMessageBox.warning(self, "Advertencia", "Por favor, selecciona un canal para transmitir.")
            return
        dialog = DeviceDialog(self)
        if dialog.exec():
            cast = dialog.get_selected()
            if cast:
                try:
                    cast.wait()
                    mc = cast.media_controller
                    mc.play_media(self.current_channel_url, "video/mp4")
                    self.current_cast = cast
                    dialog.play_pause_btn.setEnabled(True)
                    dialog.stop_btn.setEnabled(True)
                    QMessageBox.information(self, "Éxito", f"Transmitiendo a {cast.name}")
                except Exception as e:
                    QMessageBox.critical(self, "Error", f"No se pudo conectar al dispositivo:\n{e}")
         
if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    dialog = BienvenidaDialog()
    dialog.exec()
    window = M3UGUI()
    window.show()
    sys.exit(app.exec())
