# -*- coding: utf-8 -*-
import re
import os
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFileDialog, QMessageBox, QTextEdit
from PyQt6.QtGui import QLinearGradient, QPalette, QColor
from PyQt6.QtCore import Qt
import sys

class IPTVExtractorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Laboratorio Python - Extractor de Listas IPTV")
        self.setGeometry(100, 100, 450, 450)

        # Widget principal y layout vertical
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # Título principal
        title_label = QLabel("Laboratorio Python\nExtractor de Listas IPTV")
        title_label.setStyleSheet("""
            font-size: 22px;
            font-weight: bold;
            font-family: 'Arial', sans-serif;
            color: #1A3C5A;
            padding: 15px;
        """)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(title_label)

        # Layout para los botones y etiquetas
        main_layout.addStretch()  # Espacio para centrar verticalmente

        # Área de texto para pegar contenido (inicialmente oculta)
        self.text_input = QTextEdit()
        self.text_input.setPlaceholderText("Pega aquí el texto con las listas IPTV...")
        self.text_input.setStyleSheet("""
            font-size: 14px;
            font-family: 'Arial', sans-serif;
            padding: 8px;
            border: 1px solid #B0BEC5;
            border-radius: 5px;
            background-color: #F9FAFB;
        """)
        self.text_input.setFixedHeight(100)
        self.text_input.hide()  # Oculta por defecto
        main_layout.addWidget(self.text_input)

        # Fila para Pegar Texto
        paste_row = QHBoxLayout()
        paste_label = QLabel("Pegar Texto")
        paste_label.setStyleSheet("""
            font-size: 14px;
            font-family: 'Arial', sans-serif;
            color: #1A3C5A;
            padding: 5px;
        """)
        paste_row.addWidget(paste_label)
        paste_row.addStretch()
        self.paste_button = QPushButton("")
        self.paste_button.setStyleSheet("""
            QPushButton {
                background: qradialgradient(cx:0.3, cy:0.3, radius:0.6, stop:0 #4FC3F7, stop:1 #0288D1);
                border-radius: 25px;
                width: 50px;
                height: 50px;
                border: 2px solid #01579B;
            }
            QPushButton:hover {
                background: qradialgradient(cx:0.3, cy:0.3, radius:0.6, stop:0 #81D4FA, stop:1 #4FC3F7);
            }
            QPushButton:pressed {
                background: qradialgradient(cx:0.3, cy:0.3, radius:0.6, stop:0 #0288D1, stop:1 #01579B);
                border: 2px solid #01376B;
            }
        """)
        self.paste_button.clicked.connect(self.toggle_text_input)
        paste_row.addWidget(self.paste_button)
        main_layout.addLayout(paste_row)

        # Fila para Seleccionar Archivo
        select_row = QHBoxLayout()
        select_label = QLabel("Seleccionar Archivo")
        select_label.setStyleSheet("""
            font-size: 14px;
            font-family: 'Arial', sans-serif;
            color: #1A3C5A;
            padding: 5px;
        """)
        select_row.addWidget(select_label)
        select_row.addStretch()
        self.select_button = QPushButton("")
        self.select_button.setStyleSheet("""
            QPushButton {
                background: qradialgradient(cx:0.3, cy:0.3, radius:0.6, stop:0 #4FC3F7, stop:1 #0288D1);
                border-radius: 25px;
                width: 50px;
                height: 50px;
                border: 2px solid #01579B;
            }
            QPushButton:hover {
                background: qradialgradient(cx:0.3, cy:0.3, radius:0.6, stop:0 #81D4FA, stop:1 #4FC3F7);
            }
            QPushButton:pressed {
                background: qradialgradient(cx:0.3, cy:0.3, radius:0.6, stop:0 #0288D1, stop:1 #01579B);
                border: 2px solid #01376B;
            }
        """)
        self.select_button.clicked.connect(self.select_file)
        select_row.addWidget(self.select_button)
        main_layout.addLayout(select_row)

        # Fila para Extraer
        extract_row = QHBoxLayout()
        extract_label = QLabel("Extraer")
        extract_label.setStyleSheet("""
            font-size: 14px;
            font-family: 'Arial', sans-serif;
            color: #1A3C5A;
            padding: 5px;
        """)
        extract_row.addWidget(extract_label)
        extract_row.addStretch()
        self.extract_button = QPushButton("")
        self.extract_button.setStyleSheet("""
            QPushButton {
                background: qradialgradient(cx:0.3, cy:0.3, radius:0.6, stop:0 #FF8A65, stop:1 #F4511E);
                border-radius: 25px;
                width: 50px;
                height: 50px;
                border: 2px solid #D84315;
            }
            QPushButton:hover {
                background: qradialgradient(cx:0.3, cy:0.3, radius:0.6, stop:0 #FFAB91, stop:1 #FF8A65);
            }
            QPushButton:pressed {
                background: qradialgradient(cx:0.3, cy:0.3, radius:0.6, stop:0 #F4511E, stop:1 #D84315);
                border: 2px solid #B33A12;
            }
            QPushButton:disabled {
                background: qradialgradient(cx:0.3, cy:0.3, radius:0.6, stop:0 #CCCCCC, stop:1 #AAAAAA);
                border: 2px solid #999999;
            }
        """)
        self.extract_button.setEnabled(False)
        self.extract_button.clicked.connect(self.extract_iptv_and_combo)
        extract_row.addWidget(self.extract_button)
        main_layout.addLayout(extract_row)

        # Fila para Salir
        exit_row = QHBoxLayout()
        exit_label = QLabel("Salir")
        exit_label.setStyleSheet("""
            font-size: 14px;
            font-family: 'Arial', sans-serif;
            color: #1A3C5A;
            padding: 5px;
        """)
        exit_row.addWidget(exit_label)
        exit_row.addStretch()
        self.exit_button = QPushButton("")
        self.exit_button.setStyleSheet("""
            QPushButton {
                background: qradialgradient(cx:0.3, cy:0.3, radius:0.6, stop:0 #78909C, stop:1 #546E7A);
                border-radius: 25px;
                width: 50px;
                height: 50px;
                border: 2px solid #455A64;
            }
            QPushButton:hover {
                background: qradialgradient(cx:0.3, cy:0.3, radius:0.6, stop:0 #90A4AE, stop:1 #78909C);
            }
            QPushButton:pressed {
                background: qradialgradient(cx:0.3, cy:0.3, radius:0.6, stop:0 #546E7A, stop:1 #455A64);
                border: 2px solid #37474F;
            }
        """)
        self.exit_button.clicked.connect(QApplication.quit)
        exit_row.addWidget(self.exit_button)
        main_layout.addLayout(exit_row)

        # Crédito "Hecho por Charly"
        credit_label = QLabel("Hecho por Charly")
        credit_label.setStyleSheet("""
            font-size: 12px;
            font-family: 'Arial', sans-serif;
            color: #546E7A;
            padding: 5px;
        """)
        credit_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        main_layout.addWidget(credit_label)

        main_layout.addStretch()  # Espacio para centrar verticalmente

        # Variables para almacenar el archivo seleccionado o texto pegado
        self.input_file = None
        self.input_text = None
        self.using_text_input = False

        # Fondo claro
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor("#F5F7FA"))  # Gris claro suave
        self.setPalette(palette)

    def toggle_text_input(self):
        if self.text_input.isHidden():
            self.text_input.show()
            self.using_text_input = True
            self.input_file = None
            self.select_button.setEnabled(False)
            self.extract_button.setEnabled(True)
        else:
            self.text_input.hide()
            self.using_text_input = False
            self.input_text = None
            self.select_button.setEnabled(True)
            self.extract_button.setEnabled(bool(self.input_file))

    def select_file(self):
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar archivo de entrada", "",
            "Archivos de texto (*.txt);;Todos los archivos (*)"
        )
        if file_name:
            self.input_file = file_name
            self.using_text_input = False
            self.text_input.hide()
            self.select_button.setEnabled(True)
            self.extract_button.setEnabled(True)
            QMessageBox.information(self, "Archivo seleccionado", f"Archivo seleccionado: {os.path.basename(file_name)}")
        else:
            self.input_file = None
            if not self.using_text_input:
                self.extract_button.setEnabled(False)

    def extract_iptv_and_combo(self):
        if self.using_text_input:
            content = self.text_input.toPlainText()
            if not content.strip():
                QMessageBox.critical(self, "Error", "Por favor, pega algún texto antes de extraer")
                return
        else:
            if not self.input_file:
                QMessageBox.critical(self, "Error", "Por favor, selecciona un archivo primero")
                return
            try:
                with open(self.input_file, 'r', encoding='utf-8') as f:
                    content = f.read()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Error al leer {self.input_file}: {e}")
                return

        # Archivos de salida
        iptv_output = 'listas.txt'
        combo_output = 'combo.txt'

        # Expresiones regulares
        iptv_pattern = r'(?:http|https|rtmp|rtsp)://[^\s]*(?:username|user)=[^\s&]+&(?:password|pass)=[^\s&]+[^\s]*'
        combo_pattern = r'(?:username|user)=([^&]+)&(?:password|pass)=([^&\s]+)'

        # Extraer listas IPTV
        iptv_lists = re.findall(iptv_pattern, content)

        # Extraer combinaciones user:pass
        combos = re.findall(combo_pattern, content)

        # Guardar listas IPTV en listas.txt (modo append)
        if iptv_lists:
            try:
                with open(iptv_output, 'a', encoding='utf-8') as f:
                    for url in iptv_lists:
                        f.write(url + '\n')
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Error al escribir en {iptv_output}: {e}")
                return

        # Guardar combinaciones en combo.txt (modo append)
        if combos:
            try:
                with open(combo_output, 'a', encoding='utf-8') as f:
                    for user, passwd in combos:
                        f.write(f"{user}:{passwd}\n")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Error al escribir en {combo_output}: {e}")
                return

        # Eliminar duplicados en listas.txt
        try:
            if os.path.exists(iptv_output):
                with open(iptv_output, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                seen = set()
                unique_lines = [line for line in lines if not (line.strip() in seen or seen.add(line.strip()))]
                with open(iptv_output, 'w', encoding='utf-8') as f:
                    f.writelines(unique_lines)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error al eliminar duplicados en {iptv_output}: {e}")
            return

        # Eliminar duplicados en combo.txt
        try:
            if os.path.exists(combo_output):
                with open(combo_output, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                seen = set()
                unique_lines = [line for line in lines if not (line.strip() in seen or seen.add(line.strip()))]
                with open(combo_output, 'w', encoding='utf-8') as f:
                    f.writelines(unique_lines)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error al eliminar duplicados en {combo_output}: {e}")
            return

        # Mostrar mensaje de éxito
        QMessageBox.information(
            self, "Éxito",
            f"Extracción completada.\n"
            f"Agregadas {len(iptv_lists)} listas a {iptv_output}\n"
            f"Agregadas {len(combos)} combinaciones a {combo_output}"
        )

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = IPTVExtractorWindow()
    window.show()
    sys.exit(app.exec())
