# -*- coding: utf-8 -*-
import os
import re
import sys
import shutil
import datetime

# Ruta del archivo original
ORIGINAL_FILE = os.path.join(os.path.dirname(__file__), "lisperver5.py")
# Ruta del archivo de respaldo
BACKUP_FILE = os.path.join(os.path.dirname(__file__), f"lisperver5_backup_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.py")

def create_backup():
    """Crea una copia de seguridad del archivo original"""
    try:
        if os.path.exists(ORIGINAL_FILE):
            shutil.copy2(ORIGINAL_FILE, BACKUP_FILE)
            print(f"✅ Copia de seguridad creada: {BACKUP_FILE}")
            return True
        else:
            print(f"❌ Error: No se encontró el archivo {ORIGINAL_FILE}")
            return False
    except Exception as e:
        print(f"❌ Error al crear copia de seguridad: {e}")
        return False

def apply_patch():
    """Aplica los cambios al archivo lisperver5.py"""
    if not os.path.exists(ORIGINAL_FILE):
        print(f"❌ Error: No se encontró el archivo {ORIGINAL_FILE}")
        return False
    
    try:
        # Leer el contenido del archivo original
        with open(ORIGINAL_FILE, "r", encoding="utf-8") as f:
            content = f.read()
        
        # 1. Importar el módulo de detección automática
        import_pattern = r"import json\nimport logging\nimport time"
        import_replacement = "import json\nimport logging\nimport time\n\n# Importar módulo de detección automática de Android TV\ntry:\n    import auto_detect_android_tv\nexcept ImportError:\n    print(\"Módulo auto_detect_android_tv no encontrado. Algunas funciones no estarán disponibles.\")\n"
        content = content.replace(import_pattern, import_replacement)
        
        # 2. Modificar la función cast_to_chromecast para incluir detección automática
        cast_pattern = r"def cast_to_chromecast\(self\):\s+if not self\.current_channel_url:\s+QMessageBox\.warning\(self, \"Advertencia\", \"Por favor, selecciona un canal para transmitir\.\"\)\s+return\s+\s+self\.discovery_thread = ChromecastDiscoveryThread\(\)\s+self\.discovery_thread\.discovered\.connect\(self\.on_chromecast_discovered_multi\)\s+self\.discovery_thread\.error\.connect\(lambda msg: QMessageBox\.critical\(self, \"Error\", f\"Error al buscar dispositivos:\\n{msg}\"\)\)\s+self\.discovery_thread\.start\(\)"
        cast_replacement = "def cast_to_chromecast(self):\n        if not self.current_channel_url:\n            QMessageBox.warning(self, \"Advertencia\", \"Por favor, selecciona un canal para transmitir.\")\n            return\n        \n        # Intentar detectar automáticamente dispositivos Android TV\n        try:\n            if 'auto_detect_android_tv' in sys.modules:\n                logger.info(\"Ejecutando detección automática de dispositivos Android TV...\")\n                auto_detect_android_tv.auto_detect_and_update()\n        except Exception as e:\n            logger.error(f\"Error en detección automática: {e}\")\n        \n        self.discovery_thread = ChromecastDiscoveryThread()\n        self.discovery_thread.discovered.connect(self.on_chromecast_discovered_multi)\n        self.discovery_thread.error.connect(lambda msg: QMessageBox.critical(self, \"Error\", f\"Error al buscar dispositivos:\\n{msg}\"))\n        self.discovery_thread.start()"
        
        # Usar expresión regular para reemplazar con mayor precisión
        content = re.sub(cast_pattern, cast_replacement, content)
        
        # 3. Modificar la función on_chromecast_discovered_multi para mejorar la detección
        discovered_pattern = r"def on_chromecast_discovered_multi\(self, devices\):\s+# --- Agregar automáticamente dispositivos detectados al JSON de confianza ---\s+trusted = load_trusted_devices\(\)\s+nuevos = \[\]\s+for d in devices:\s+if any\(x in \(d\.get\('model_name', ''\)\.lower\(\) \+ d\.get\('friendly_name', ''\)\.lower\(\)\)\s+for x in \['chromecast', 'android tv', 'google tv', 'google cast'\]\):\s+if not any\(td\['host'\] == d\['host'\] and td\['port'\] == d\['port'\] for td in trusted\):\s+nuevos\.append\(d\)\s+if nuevos:\s+trusted\.extend\(nuevos\)\s+save_trusted_devices\(trusted\)"
        discovered_replacement = "def on_chromecast_discovered_multi(self, devices):\n        # --- Agregar automáticamente dispositivos detectados al JSON de confianza ---\n        trusted = load_trusted_devices()\n        nuevos = []\n        for d in devices:\n            # Buscar dispositivos que parezcan ser Chromecast o Android TV\n            if any(x in (d.get('model_name', '').lower() + d.get('friendly_name', '').lower())\n                   for x in ['chromecast', 'android tv', 'google tv', 'google cast', 'x88mini', 'x88']):\n                if not any(td['host'] == d['host'] and td['port'] == d['port'] for td in trusted):\n                    nuevos.append(d)\n                    \n                    # Actualizar también devices.json si es un dispositivo Android TV\n                    try:\n                        if 'auto_detect_android_tv' in sys.modules and \\\n                           any(x in (d.get('model_name', '').lower() + d.get('friendly_name', '').lower())\n                               for x in ['x88mini', 'x88', 'android tv']):\n                            logger.info(f\"Actualizando devices.json con dispositivo: {d['friendly_name']} ({d['host']}:{d['port']})\")\n                            devices_data = auto_detect_android_tv.load_devices()\n                            \n                            # Buscar si ya existe un dispositivo con nombre similar\n                            target_names = [\"x88mini13\", \"x88mini\", \"x88\", \"mini13\"]\n                            found = False\n                            \n                            for i, existing_device in enumerate(devices_data['devices']):\n                                if any(name in existing_device['name'].lower() for name in target_names):\n                                    # Actualizar el dispositivo existente\n                                    devices_data['devices'][i]['ip'] = d['host']\n                                    devices_data['devices'][i]['port'] = d['port']\n                                    found = True\n                                    break\n                            \n                            # Si no se encontró un dispositivo existente, agregar uno nuevo\n                            if not found:\n                                new_device = {\n                                    \"name\": d['friendly_name'],\n                                    \"ip\": d['host'],\n                                    \"port\": d['port'],\n                                    \"endpoint\": \"/\"\n                                }\n                                devices_data['devices'].append(new_device)\n                            \n                            auto_detect_android_tv.save_devices(devices_data)\n                    except Exception as e:\n                        logger.error(f\"Error al actualizar devices.json: {e}\")\n        \n        if nuevos:\n            trusted.extend(nuevos)\n            save_trusted_devices(trusted)"
        
        # Usar expresión regular para reemplazar con mayor precisión
        content = re.sub(discovered_pattern, discovered_replacement, content)
        
        # Guardar los cambios en el archivo original
        with open(ORIGINAL_FILE, "w", encoding="utf-8") as f:
            f.write(content)
        
        print(f"✅ Cambios aplicados correctamente a {ORIGINAL_FILE}")
        return True
    
    except Exception as e:
        print(f"❌ Error al aplicar los cambios: {e}")
        return False

def main():
    print("=== Aplicando parche para detección automática de Android TV en lisperver5.py ===")
    
    # Crear copia de seguridad
    if not create_backup():
        response = input("¿Desea continuar sin copia de seguridad? (s/n): ")
        if response.lower() != 's':
            print("Operación cancelada.")
            return
    
    # Aplicar cambios
    if apply_patch():
        print("\n✅ Parche aplicado correctamente.")
        print("\nAhora lisperver5.py detectará automáticamente la IP correcta del dispositivo Android TV")
        print("y actualizará el archivo devices.json sin intervención del usuario.")
    else:
        print("\n❌ No se pudo aplicar el parche. Revise los errores anteriores.")

if __name__ == "__main__":
    main()