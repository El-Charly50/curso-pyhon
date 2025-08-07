# -*- coding: utf-8 -*-
import sys
import os
import subprocess
import re
import requests
import mpv
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QMessageBox, QScrollArea, QCheckBox, QGroupBox, QListWidget,
    QTabWidget, QDialog, QTextEdit, QListWidgetItem, QFileDialog, QFrame,
    QSlider, QStyle
)
from PyQt6.QtGui import QIcon
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer

# --- Verificación e instalación de módulos requeridos ---
REQUIRED = ["requests", "PyQt6", "python-mpv"]
for pkg in REQUIRED:
    try:
        __import__(pkg if pkg != "PyQt6" else "PyQt6.QtWidgets")
    except ImportError:
        print(f"Instalando módulo requerido: {pkg} ...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", pkg])

# --- Configuración de MPV ---
mpv_path = r"C:\mpv"
if not os.path.exists(mpv_path):
    print(f"Error: La ruta de MPV ({mpv_path}) no existe. Crea la carpeta C:\\mpv y coloca libmpv-2.dll en ella.")
    sys.exit(1)

# Verificar DLLs
dll_files = ["libmpv-2.dll", "mpv-1.dll", "mpv-2.dll"]  # Priorizamos libmpv-2.dll
dll_found = False
for dll in dll_files:
    if os.path.exists(os.path.join(mpv_path, dll)):
        dll_found = True
        os.environ["PATH"] = mpv_path + os.pathsep + os.environ["PATH"]
        break
if not dll_found:
    print(f"Error: No se encontraron libmpv-2.dll, mpv-1.dll o mpv-2.dll en {mpv_path}. Descarga libmpv-2.dll desde https://sourceforge.net/projects/mpv-player-windows/files/libmpv/.")
    sys.exit(1)

# --- Estilo global para la aplicación con gradientes y botones redondeados ---
APP_STYLE = """
QWidget {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #b2ebf2, stop:1 #80deea);
    color: #00695c;
    font-size: 15px;
}
QLabel, QGroupBox {
    color: #00796b;
    font-size: 15px;
    background: transparent;
}
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4dd0e1, stop:1 #00bcd4);
    color: #00695c;
    border: 1px solid #00bcd4;
    border-radius: 15px;
    padding: 8px 18px;
}
QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #00bcd4, stop:1 #26c6da);
    color: #ffffff;
}
QPushButton[objectName="playback_play_btn"], QPushButton[objectName="playback_pause_btn"],
QPushButton[objectName="playback_stop_btn"], QPushButton[objectName="playback_prev_btn"],
QPushButton[objectName="playback_next_btn"] {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4dd0e1, stop:1 #00bcd4);
    border-radius: 20px;
    padding: 0px;
}
QPushButton[objectName="playback_play_btn"]:hover, QPushButton[objectName="playback_pause_btn"]:hover,
QPushButton[objectName="playback_stop_btn"]:hover, QPushButton[objectName="playback_prev_btn"]:hover,
QPushButton[objectName="playback_next_btn"]:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #00bcd4, stop:1 #26c6da);
}
QLineEdit, QTextEdit, QListWidget, QComboBox {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #e0f7fa, stop:1 #b2ebf2);
    color: #00695c;
    border: 1px solid #00bcd4;
    border-radius: 8px;
    padding: 6px;
}
QListWidget::item:selected {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4dd0e1, stop:1 #00bcd4);
    color: #004d40;
}
QTabWidget::pane {
    border: 1px solid #00bcd4;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #b2ebf2, stop:1 #80deea);
}
QTabBar::tab {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #80deea, stop:1 #4dd0e1);
    border: 1px solid #00bcd4;
    border-radius: 8px;
    padding: 5px;
}
QTabBar::tab:selected {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4dd0e1, stop:1 #00bcd4);
}
QScrollArea {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #b2ebf2, stop:1 #80deea);
}
QCheckBox {
    color: #00796b;
    font-size: 14px;
    background: transparent;
}
QSlider {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #b2ebf2, stop:1 #80deea);
}
QMessageBox {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #b2ebf2, stop:1 #80deea);
    color: #00695c;
}
"""

# --- Funciones de parseo M3U (sin cambios) ---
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

from concurrent.futures import ThreadPoolExecutor, as_completed

class DescargarThread(QThread):
    finished = pyqtSignal(str)
    def __init__(self, url):
        super().__init__()
        self.url = url
    def run(self):
        result = descargar_m3u(self.url)
        self.finished.emit(result)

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

class BienvenidaDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Bienvenido al Laboratorio Python")
        self.setFixedSize(500, 340)
        self.setStyleSheet("""
            QDialog {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #e0f7fa, stop:1 #b2ebf2);
            }
            QLabel {
                color: #00796b;
                font-size: 17px;
                background: transparent;
            }
            QTextEdit {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #e0f7fa, stop:1 #b2ebf2);
                color: #00695c;
                font-size: 15px;
                border-radius: 8px;
            }
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4dd0e1, stop:1 #00bcd4);
                color: #00695c;
                font-size: 15px;
                border-radius: 15px;
                padding: 8px 18px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #00bcd4, stop:1 #26c6da);
                color: #fff;
            }
        """)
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
        founders.setStyleSheet("color: #009688; font-weight: bold; font-size: 14px; background: transparent;")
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

class VideoFrame(QFrame):
    def __init__(self, parent):
        super().__init__(parent)
        self.setStyleSheet("background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #b2ebf2, stop:1 #80deea);")
        self.setMouseTracking(True)
        self.player = None
        try:
            self.player = mpv.MPV(
                wid=str(int(self.winId())),
                vo='direct3d',  # Intentar 'direct3d' primero
                ytdl='no',
                log_handler=self.log_handler,
                http_header_fields=[
                    'User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                    'Referer: https://micaplay.net',
                    'Accept: */*'
                ],
                cache_secs=10,  # Tiempo de caché en segundos
                http_timeout=30,  # Timeout para conexiones HTTP
                hwdec='no',
                sub_auto='all',
                sub_border_color='0.0/0.0/0.0/0.0',
                sub_back_color='0.0/0.0/0.0/0.0',
                sub_color='#000000',
                sub_border_size=2.0
            )
        except Exception as e:
            try:
                # Fallback a vo='gpu'
                self.player = mpv.MPV(
                    wid=str(int(self.winId())),
                    vo='gpu',
                    ytdl='no',
                    log_handler=self.log_handler,
                    cache_secs=10,
                    http_timeout=30,
                    hwdec='no',
                    sub_auto='all',
                    sub_border_color='0.0/0.0/0.0/0.0',
                    sub_back_color='0.0/0.0/0.0/0.0',
                    sub_color='#000000',
                    sub_border_size=2.0
                )
                print("Advertencia: No se pudo usar vo='direct3d' con headers, se cambió a vo='gpu'.")
            except Exception as e2:
                error_msg = (
                    f"No se pudo inicializar MPV:\n{e2}\n\n"
                    f"Asegúrate de que libmpv-2.dll esté en C:\\mpv y sea compatible con tu versión de Python (3.13.2, 64-bit).\n"
                    f"Posibles causas:\n"
                    f"- Permisos insuficientes: Ejecuta el script como administrador.\n"
                    f"- DLL incompatible: Descarga una build reciente desde https://sourceforge.net/projects/mpv-player-windows/files/libmpv/.\n"
                    f"- Antivirus: Añade C:\\mpv como excepción en tu antivirus."
                )
                QMessageBox.critical(self, "Error", error_msg)
                self.player = None

    def log_handler(self, loglevel, component, message):
        log_file = os.path.join(os.getcwd(), "m3u", "mpv_log.txt")
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(f"[{loglevel}] {component}: {message}\n")

    def mouseDoubleClickEvent(self, event):
        if self.player:
            try:
                self.player.fullscreen = not self.player.fullscreen
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo cambiar a pantalla completa:\n{e}")
        super().mouseDoubleClickEvent(event)

class M3UGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Laboratorio Python - Lista M3U Personalizada | Percia & Charly")
        self.setMinimumSize(900, 700)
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
        self.init_ui()
        self.setStyleSheet(APP_STYLE)

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        # --- PESTAÑA 1: Selección de grupos ---
        tab1 = QWidget()
        tab1_layout = QVBoxLayout(tab1)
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
        tab5_layout.addWidget(self.playback_list)

        # Área de video
        self.video_frame = VideoFrame(self)
        self.video_frame.setMinimumHeight(300)
        tab5_layout.addWidget(self.video_frame)

        # Controles de reproducción
        controls_layout = QHBoxLayout()

        self.playback_play_btn = QPushButton(objectName="playback_play_btn")
        self.playback_play_btn.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay))
        self.playback_play_btn.setFixedSize(40, 40)
        self.playback_play_btn.clicked.connect(self.playback_play_channel)
        self.playback_play_btn.setEnabled(False)
        self.playback_play_btn.setToolTip("Reproducir")
        controls_layout.addWidget(self.playback_play_btn)

        self.playback_pause_btn = QPushButton(objectName="playback_pause_btn")
        self.playback_pause_btn.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPause))
        self.playback_pause_btn.setFixedSize(40, 40)
        self.playback_pause_btn.clicked.connect(self.playback_pause_channel)
        self.playback_pause_btn.setEnabled(False)
        self.playback_pause_btn.setToolTip("Pausar")
        controls_layout.addWidget(self.playback_pause_btn)

        self.playback_stop_btn = QPushButton(objectName="playback_stop_btn")
        self.playback_stop_btn.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaStop))
        self.playback_stop_btn.setFixedSize(40, 40)
        self.playback_stop_btn.clicked.connect(self.playback_stop_channel)
        self.playback_stop_btn.setEnabled(False)
        self.playback_stop_btn.setToolTip("Detener")
        controls_layout.addWidget(self.playback_stop_btn)

        self.playback_prev_btn = QPushButton(objectName="playback_prev_btn")
        self.playback_prev_btn.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaSkipBackward))
        self.playback_prev_btn.setFixedSize(40, 40)
        self.playback_prev_btn.clicked.connect(self.playback_previous_channel)
        self.playback_prev_btn.setEnabled(False)
        self.playback_prev_btn.setToolTip("Anterior")
        controls_layout.addWidget(self.playback_prev_btn)

        self.playback_next_btn = QPushButton(objectName="playback_next_btn")
        self.playback_next_btn.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaSkipForward))
        self.playback_next_btn.setFixedSize(40, 40)
        self.playback_next_btn.clicked.connect(self.playback_next_channel)
        self.playback_next_btn.setEnabled(False)
        self.playback_next_btn.setToolTip("Siguiente")
        controls_layout.addWidget(self.playback_next_btn)

        self.playback_volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.playback_volume_slider.setRange(0, 100)
        self.playback_volume_slider.setValue(100)
        self.playback_volume_slider.valueChanged.connect(self.set_volume)
        controls_layout.addWidget(QLabel("Volumen:"))
        controls_layout.addWidget(self.playback_volume_slider)

        tab5_layout.addLayout(controls_layout)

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
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                m3u_content = f.read()
            self.playback_canales = parsear_m3u_completo(m3u_content)
            self.playback_canales = sorted(self.playback_canales, key=lambda x: x['name'].lower())
            if not self.playback_canales:
                QMessageBox.warning(self, "Advertencia", "El archivo M3U no contiene canales válidos.")
                return
            msg = QMessageBox()
            msg.setWindowTitle("Verificar Canales")
            msg.setText("¿Deseas verificar los canales activos de esta lista antes de reproducir?")
            msg.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            msg.setDefaultButton(QMessageBox.StandardButton.Yes)
            if msg.exec() == QMessageBox.StandardButton.Yes:
                self.playback_verified = True
                self.playback_load_btn.setEnabled(False)
                self.playback_list.clear()
                self.verif_thread = VerificarCanalesThread(self.playback_canales)
                self.verif_thread.finished.connect(self.on_playback_verification_finished)
                self.verif_thread.start()
            else:
                self.playback_verified = False
                self.playback_list.clear()
                for canal in self.playback_canales:
                    self.playback_list.addItem(f"{canal['group']} - {canal['name']}")
                self.playback_play_btn.setEnabled(bool(self.playback_canales))
                self.playback_prev_btn.setEnabled(bool(self.playback_canales))
                self.playback_next_btn.setEnabled(bool(self.playback_canales))
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error al cargar el archivo M3U:\n{e}")

    def on_playback_verification_finished(self, activos):
        self.playback_list.clear()
        self.playback_canales_all = self.playback_canales
        self.playback_canales = activos
        for canal in self.playback_canales:
            self.playback_list.addItem(f"✅ {canal['group']} - {canal['name']}")
        QMessageBox.information(self, "Verificación Completada", 
                                f"Canales activos: {len(self.playback_canales)} / {len(self.playback_canales_all)}")
        self.playback_load_btn.setEnabled(True)
        self.playback_play_btn.setEnabled(bool(self.playback_canales))
        self.playback_prev_btn.setEnabled(bool(self.playback_canales))
        self.playback_next_btn.setEnabled(bool(self.playback_canales))

    def playback_play_channel(self):
        if not self.video_frame.player:
            error_msg = (
                f"No se pudo inicializar MPV.\n"
                f"Asegúrate de que libmpv-2.dll esté en C:\\mpv y sea compatible con Python 3.13.2.\n"
                f"Posibles causas:\n"
                f"- Permisos insuficientes: Ejecuta el script como administrador.\n"
                f"- DLL incompatible: Descarga una build reciente desde https://sourceforge.net/projects/mpv-player-windows/files/libmpv/.\n"
                f"- Antivirus: Añade C:\\mpv como excepción en tu antivirus."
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
        url = canal['url']
        try:
            self.video_frame.player.play(url)
            self.video_frame.player.wait_for_property('core-idle', False, timeout=10)  # Espera a que empiece la reproducción
            self.playback_play_btn.setEnabled(False)
            self.playback_pause_btn.setEnabled(True)
            self.playback_stop_btn.setEnabled(True)
            self.playback_prev_btn.setEnabled(True)
            self.playback_next_btn.setEnabled(True)
        except Exception as e:
            log_file = os.path.join(self.m3u_dir, "mpv_log.txt")
            log_content = ""
            try:
                with open(log_file, "r", encoding="utf-8") as f:
                    log_content = f.read()[-2000:]  # Últimos 2000 caracteres
            except:
                log_content = "No se pudo leer el registro de MPV"
            QMessageBox.critical(self, "Error", f"No se pudo reproducir el canal {canal['name']}:\n{e}\n\nDetalles del registro:\n{log_content}")

    def playback_pause_channel(self):
        if self.video_frame.player:
            try:
                self.video_frame.player.pause = not self.video_frame.player.pause
                self.playback_play_btn.setEnabled(self.video_frame.player.pause)
                self.playback_pause_btn.setEnabled(not self.video_frame.player.pause)
            except Exception as e:
                QMessageBox.warning(self, "Advertencia", f"No se pudo pausar/reanudar:\n{e}")

    def playback_stop_channel(self):
        if self.video_frame.player:
            try:
                self.video_frame.player.command('stop')
                self.playback_play_btn.setEnabled(True)
                self.playback_pause_btn.setEnabled(False)
                self.playback_stop_btn.setEnabled(False)
                self.playback_prev_btn.setEnabled(False)
                self.playback_next_btn.setEnabled(False)
            except Exception as e:
                QMessageBox.warning(self, "Advertencia", f"No se pudo detener:\n{e}")

    def playback_previous_channel(self):
        current_index = self.playback_list.currentRow()
        if current_index > 0:
            self.playback_list.setCurrentRow(current_index - 1)
            self.playback_play_channel()

    def playback_next_channel(self):
        current_index = self.playback_list.currentRow()
        if current_index < self.playback_list.count() - 1:
            self.playback_list.setCurrentRow(current_index + 1)
            self.playback_play_channel()

    def set_volume(self):
        if self.video_frame.player:
            try:
                volume = self.playback_volume_slider.value()
                self.video_frame.player.volume = volume
            except Exception as e:
                QMessageBox.warning(self, "Advertencia", f"No se pudo ajustar el volumen:\n{e}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(APP_STYLE)
    bienvenida = BienvenidaDialog()
    bienvenida.exec()
    window = M3UGUI()
    window.show()
    sys.exit(app.exec())
