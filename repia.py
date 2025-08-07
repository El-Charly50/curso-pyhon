import sys
import os
import requests
import json
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QMessageBox, QScrollArea, QCheckBox, QGroupBox, QListWidget,
    QTabWidget, QDialog, QTextEdit
)
from PyQt6.QtCore import Qt

def descargar_m3u(url):
    headers = {
        'User-Agent': 'Mozilla/5.0',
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
    for i in range(len(lineas)):
        linea = lineas[i].strip()
        if linea.startswith('#EXTINF:'):
            name = linea.split(',')[-1].strip()
            group = "Otros"
            if 'group-title="' in linea:
                group = linea.split('group-title="')[1].split('"')[0]
            url = ""
            if i+1 < len(lineas):
                url = lineas[i+1].strip()
            canales.append({'name': name, 'group': group, 'url': url})
    return canales

class BienvenidaDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Bienvenido")
        self.setFixedSize(400, 200)
        layout = QVBoxLayout(self)
        label = QLabel("¡Bienvenido!")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)
        textedit = QTextEdit()
        textedit.setReadOnly(True)
        textedit.setPlainText("Este script te permite descargar y filtrar listas M3U de IPTV.")
        layout.addWidget(textedit)
        btn = QPushButton("Comenzar")
        btn.clicked.connect(self.accept)
        layout.addWidget(btn)

class M3UGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Laboratorio Python - Lista M3U")
        self.setMinimumSize(700, 500)
        self.canales = []
        self.unique_groups = []
        self.group_checkboxes = {}
        self.selected_groups = set()
        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        # Pestaña 1: Selección de grupos
        tab1 = QWidget()
        tab1_layout = QVBoxLayout(tab1)
        url_layout = QHBoxLayout()
        url_label = QLabel("URL de la Lista M3U:")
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
        groups_layout.addWidget(self.groups_scroll)
        self.groups_box.setLayout(groups_layout)
        tab1_layout.addWidget(self.groups_box)

        self.next1_button = QPushButton("Siguiente")
        self.next1_button.clicked.connect(self.go_to_channels_tab)
        self.next1_button.setEnabled(False)
        tab1_layout.addWidget(self.next1_button)
        self.tabs.addTab(tab1, "1. Grupos")

        # Pestaña 2: Selección de canales (simplificada)
        tab2 = QWidget()
        tab2_layout = QVBoxLayout(tab2)
        self.groups_list = QListWidget()
        tab2_layout.addWidget(QLabel("Grupos seleccionados:"))
        tab2_layout.addWidget(self.groups_list)
        self.tabs.addTab(tab2, "2. Canales")

    def load_groups(self):
        url = self.url_entry.text().strip()
        if not url:
            QMessageBox.warning(self, "Error", "Por favor, ingresa una URL de lista M3U.")
            return
        self.load_button.setEnabled(False)
        for i in reversed(range(self.groups_layout.count())):
            widget = self.groups_layout.itemAt(i).widget()
            if widget:
                widget.setParent(None)
        self.unique_groups = []
        self.group_checkboxes = {}
        self.selected_groups = set()
        self.groups_list.clear()
        self.next1_button.setEnabled(False)
        m3u_content = descargar_m3u(url)
        if m3u_content.startswith("ERROR:"):
            QMessageBox.critical(self, "Error", f"No se pudo descargar la lista:\n{m3u_content}")
            self.load_button.setEnabled(True)
            return
        self.canales = parsear_m3u_completo(m3u_content)
        if not self.canales:
            QMessageBox.warning(self, "Advertencia", "No se encontraron canales en la lista.")
            self.load_button.setEnabled(True)
            return
        grupos = set()
        for canal in self.canales:
            grupo = canal.get('group', 'Otros')
            grupos.add(grupo)
        self.unique_groups = sorted(grupos, key=lambda x: x.lower())
        for grupo in self.unique_groups:
            cb = QCheckBox(grupo)
            cb.stateChanged.connect(self.update_selected_groups)
            self.groups_layout.addWidget(cb)
            self.group_checkboxes[grupo] = cb
        self.load_button.setEnabled(True)

    def update_selected_groups(self):
        self.selected_groups = set(grupo for grupo, cb in self.group_checkboxes.items() if cb.isChecked())
        self.groups_list.clear()
        for grupo in sorted(self.selected_groups):
            self.groups_list.addItem(grupo)
        self.next1_button.setEnabled(bool(self.selected_groups))

    def go_to_channels_tab(self):
        self.tabs.setCurrentIndex(1)

if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    dialog = BienvenidaDialog()
    dialog.exec()
    window = M3UGUI()
    window.show()
    sys.exit(app.exec())