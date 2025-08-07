import sys
import os
import subprocess

# --- Verificación e instalación de módulos requeridos ---
REQUIRED = ["requests", "PyQt6"]
for pkg in REQUIRED:
    try:
        __import__(pkg if pkg != "PyQt6" else "PyQt6.QtWidgets")
    except ImportError:
        print(f"Instalando módulo requerido: {pkg} ...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", pkg])

import re
import requests
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QMessageBox, QScrollArea, QCheckBox, QGroupBox, QListWidget,
    QTabWidget, QDialog, QTextEdit, QListWidgetItem, QFileDialog
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

# --- Si usas Selenium para la pestaña 5, asegúrate de tenerlo instalado ---
try:
    import selenium
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "selenium"])

group_title_pattern = re.compile(r'group-title="([^"]+)"')

def descargar_m3u(url):
    headers = {'User-Agent': 'Mozilla/5.0'}
    try:
        resp = requests.get(url, timeout=20, headers=headers)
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
                resp = requests.head(canal['url'], timeout=3)
                if resp.status_code == 200:
                    return canal
            except Exception:
                return None
        with ThreadPoolExecutor(max_workers=70) as executor:
            futures = [executor.submit(check_channel, canal) for canal in self.canales]
            for future in as_completed(futures):
                result = future.result()
                if result:
                    activos.append(result)
        self.finished.emit(activos)

class ShortbinUploadThread(QThread):
    status_update = pyqtSignal(str)
    finished = pyqtSignal(str, str)  # raw_url, output_file_path
    error = pyqtSignal(str)

    def __init__(self, file_path):
        super().__init__()
        self.file_path = file_path

    def run(self):
        try:
            from selenium import webdriver
            from selenium.webdriver.common.by import By
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.support import expected_conditions as EC
            from selenium.webdriver.chrome.service import Service
            from selenium.webdriver.chrome.options import Options
            import time, os

            OUTPUT_URL_FILENAME = "uploaded_raw_url.txt"
            URL_BASE = "http://bin.shortbin.eu:8080/"
            driver = None
            chrome_options = Options()
            chrome_options.add_argument("--headless")
            chrome_options.add_argument("--disable-gpu")
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            service = Service()
            driver = webdriver.Chrome(service=service, options=chrome_options)
            self.status_update.emit("Navegador en modo sin cabeza iniciado.")

            if not os.path.exists(self.file_path):
                raise FileNotFoundError(f"El archivo no se encontró en la ruta: '{self.file_path}'.")

            with open(self.file_path, 'r', encoding='utf-8') as f:
                m3u_content = f.read()

            self.status_update.emit(f"Abriendo {URL_BASE}...")
            driver.get(URL_BASE)
            wait = WebDriverWait(driver, 15)
            textarea = wait.until(EC.visibility_of_element_located((By.TAG_NAME, 'textarea')))
            self.status_update.emit("Pegando el contenido del archivo en el textarea...")
            textarea.clear()
            textarea.send_keys(m3u_content)
            time.sleep(1)
            save_button = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, 'div.save.function.enabled')))
            self.status_update.emit("Haciendo clic en el botón 'Save'...")
            save_button.click()
            self.status_update.emit("Esperando que la URL cambie...")
            wait.until(EC.url_changes(URL_BASE))
            new_display_url = driver.current_url
            unique_id = new_display_url.split('/')[-1]
            raw_url = f"{URL_BASE}raw/{unique_id}"
            output_file_path = os.path.join(os.path.dirname(self.file_path), OUTPUT_URL_FILENAME)
            with open(output_file_path, 'w', encoding='utf-8') as f:
                f.write(raw_url)
            self.status_update.emit(f"✅ La URL RAW se ha guardado exitosamente en: {output_file_path}")
            self.finished.emit(raw_url, output_file_path)
        except Exception as e:
            self.error.emit(str(e))
        finally:
            try:
                if driver:
                    driver.quit()
                    self.status_update.emit("Navegador cerrado.")
            except Exception:
                pass

class BienvenidaDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Bienvenido al Laboratorio Python")
        self.setFixedSize(500, 340)
        self.setStyleSheet("""
            QDialog { background: #e0f7fa; }
            QLabel { color: #00796b; font-size: 17px; }
            QTextEdit { background: #b2ebf2; color: #00695c; font-size: 15px; border-radius: 8px; }
            QPushButton { background: #4dd0e1; color: #00695c; font-size: 15px; border-radius: 10px; padding: 8px 18px; }
            QPushButton:hover { background: #00bcd4; color: #fff; }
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
            "5. Sube tu archivo TXT a Shortbin.\n\n"
            "¡Disfruta la experiencia!"
        )
        textedit = QTextEdit()
        textedit.setReadOnly(True)
        textedit.setPlainText(texto)
        layout.addWidget(textedit)
        founders = QLabel("Fundadores: Percia, Charly, Cesar y Paula")
        founders.setAlignment(Qt.AlignmentFlag.AlignCenter)
        founders.setStyleSheet("color: #009688; font-weight: bold; font-size: 14px;")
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
        self.init_ui()
        self.setStyleSheet("""
            QWidget { background: #e0f7fa; }
            QLabel, QGroupBox { color: #00796b; font-size: 15px; }
            QStatusBar { background: #b2ebf2; color: #00796b; font-size: 15px; }
            QLineEdit { background: #b2ebf2; color: #00695c; border-radius: 8px; padding: 6px; font-size: 15px; }
            QScrollArea { background: #e0f7fa; }
            QCheckBox { color: #00796b; font-size: 14px; }
        """)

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
        self.load_button.setStyleSheet(self.button_style("#4dd0e1", "#00bcd4"))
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
        self.next1_button.setStyleSheet(self.button_style("#00bfae", "#4dd0e1"))
        self.next1_button.clicked.connect(self.go_to_channels_tab)
        self.next1_button.setEnabled(False)
        tab1_layout.addWidget(self.next1_button)
        self.tabs.addTab(tab1, "1. Grupos")

        # --- PESTAÑA 2: Selección de canales ---
        tab2 = QWidget()
        tab2_layout = QVBoxLayout(tab2)
        self.groups_list = QListWidget()
        self.groups_list.setToolTip("Haz clic en un grupo para ver sus canales")
        self.groups_list.setStyleSheet("""
            QListWidget {
                background: #b2ebf2;
                color: #00695c;
                font-size: 15px;
                border-radius: 8px;
            }
            QListWidget::item:selected {
                background: #4dd0e1;
                color: #004d40;
            }
        """)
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
        self.next2_button.setStyleSheet(self.button_style("#00bfae", "#4dd0e1"))
        self.next2_button.clicked.connect(self.go_to_verification_tab)
        tab2_layout.addWidget(self.next2_button)
        self.tabs.addTab(tab2, "2. Canales")

        # --- PESTAÑA 3: Verificación de canales activos ---
        tab3 = QWidget()
        tab3_layout = QVBoxLayout(tab3)
        self.verif_label = QLabel("Haz clic en 'Verificar canales activos' para comprobar el estado de los canales seleccionados.")
        tab3_layout.addWidget(self.verif_label)
        self.verif_button = QPushButton("Verificar canales activos")
        self.verif_button.setStyleSheet(self.button_style("#00bfae", "#4dd0e1"))
        self.verif_button.clicked.connect(self.verificar_canales_activos)
        tab3_layout.addWidget(self.verif_button)
        self.verif_list = QListWidget()
        tab3_layout.addWidget(self.verif_list)
        self.next3_button = QPushButton("Siguiente")
        self.next3_button.setStyleSheet(self.button_style("#00bfae", "#4dd0e1"))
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
        self.save_button_m3u.setStyleSheet(self.button_style("#00bfae", "#4dd0e1"))
        self.save_button_txt.setStyleSheet(self.button_style("#00bfae", "#4dd0e1"))
        self.save_button_m3u.clicked.connect(self.save_filtered_list_m3u)
        self.save_button_txt.clicked.connect(self.save_filtered_list_txt)
        save_layout.addWidget(QLabel("Nombre de archivo:"))
        save_layout.addWidget(self.save_path_entry)
        save_layout.addWidget(self.save_button_m3u)
        save_layout.addWidget(self.save_button_txt)
        tab4_layout.addLayout(save_layout)
        self.tabs.addTab(tab4, "4. Guardar")

        # --- PESTAÑA 5: Subir a Shortbin ---
        tab5 = QWidget()
        tab5_layout = QVBoxLayout(tab5)
        tab5_layout.addWidget(QLabel("Subir archivo TXT a Shortbin y obtener URL RAW:"))

        self.shortbin_file_entry = QLineEdit()
        self.shortbin_file_entry.setPlaceholderText("Selecciona el archivo TXT a subir")
        tab5_layout.addWidget(self.shortbin_file_entry)

        self.shortbin_browse_btn = QPushButton("Buscar Archivo")
        self.shortbin_browse_btn.clicked.connect(self.shortbin_browse_file)
        tab5_layout.addWidget(self.shortbin_browse_btn)

        self.shortbin_upload_btn = QPushButton("Subir a Shortbin")
        self.shortbin_upload_btn.clicked.connect(self.shortbin_start_upload)
        tab5_layout.addWidget(self.shortbin_upload_btn)

        self.shortbin_status = QLabel("Esperando selección de archivo...")
        tab5_layout.addWidget(self.shortbin_status)

        self.tabs.addTab(tab5, "5. Shortbin")

        self.tabs.setTabEnabled(1, False)
        self.tabs.setTabEnabled(2, False)
        self.tabs.setTabEnabled(3, False)
        self.tabs.setTabEnabled(4, True)
        self.tabs.setTabEnabled(5, True)

    def button_style(self, color1, color2):
        return f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 {color1}, stop:1 {color2});
                color: #00695c; font-size: 15px; font-weight: bold;
                border-radius: 14px; padding: 8px 18px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 {color2}, stop:1 {color1});
                color: #fff;
            }}
        """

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
        self.verif_list.clear()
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
            # --- Actualiza el campo de la pestaña 5 automáticamente ---
            self.shortbin_file_entry.setText(output_path)
            self.shortbin_status.setText("Archivo TXT generado listo para subir a Shortbin.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error al guardar el archivo:\n{e}")

    # --- Métodos para la pestaña Shortbin ---
    def shortbin_browse_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Seleccionar archivo TXT", "", "Archivos de texto (*.txt);;Todos los archivos (*)")
        if file_path:
            self.shortbin_file_entry.setText(file_path)
            self.shortbin_status.setText("Archivo seleccionado. ¡Listo para subir!")
        else:
            self.shortbin_status.setText("Selección de archivo cancelada.")

    def shortbin_start_upload(self):
        file_path = self.shortbin_file_entry.text().strip()
        if not file_path or not os.path.exists(file_path):
            QMessageBox.warning(self, "Error", "Por favor, selecciona un archivo TXT válido.")
            return
        self.shortbin_upload_btn.setEnabled(False)
        self.shortbin_status.setText("Iniciando carga, por favor espera...")

        self.shortbin_thread = ShortbinUploadThread(file_path)
        self.shortbin_thread.status_update.connect(self.shortbin_status.setText)
        self.shortbin_thread.finished.connect(self.shortbin_upload_success)
        self.shortbin_thread.error.connect(self.shortbin_upload_error)
        self.shortbin_thread.start()

    def shortbin_upload_success(self, raw_url, output_file_path):
        self.shortbin_upload_btn.setEnabled(True)
        QMessageBox.information(self, "Éxito", f"¡La URL se ha subido y guardado!\n\nURL RAW: {raw_url}\nGuardada en: {output_file_path}")

    def shortbin_upload_error(self, error_msg):
        self.shortbin_upload_btn.setEnabled(True)
        self.shortbin_status.setText(f"❌ Ocurrió un error durante la carga: {error_msg}")
        QMessageBox.critical(self, "Error de Carga", error_msg)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    bienvenida = BienvenidaDialog()
    bienvenida.exec()
    window = M3UGUI()
    window.show()
    sys.exit(app.exec())