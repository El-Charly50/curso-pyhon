# -*- coding: utf-8 -*-
import os
import sys
import json
import socket
import logging
import time
from datetime import datetime

# Configuración de logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('detectar_android_tv')

# Archivos de configuración
DEVICES_FILE = "devices.json"
TRUSTED_DEVICES_FILE = "trusted_cast_devices.json"

def load_devices():
    """Carga el archivo devices.json"""
    if os.path.exists(DEVICES_FILE):
        try:
            with open(DEVICES_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error al cargar {DEVICES_FILE}: {e}")
            return {"devices": []}
    return {"devices": []}

def save_devices(devices_data):
    """Guarda el archivo devices.json"""
    try:
        with open(DEVICES_FILE, "w", encoding="utf-8") as f:
            json.dump(devices_data, f, indent=2)
        logger.info(f"Archivo {DEVICES_FILE} actualizado correctamente")
        return True
    except Exception as e:
        logger.error(f"Error al guardar {DEVICES_FILE}: {e}")
        return False

def is_port_open(host, port, timeout=2):
    """Verifica si un puerto está abierto en un host"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
        sock.close()
        return result == 0
    except Exception as e:
        logger.error(f"Error al verificar puerto {host}:{port} - {e}")
        return False

def is_android_tv_device(device):
    """Determina si un dispositivo es un Android TV basado en su nombre o modelo"""
    # Nombres y modelos comunes de dispositivos Android TV
    android_tv_keywords = [
        'android tv', 'androidtv', 'android', 'google tv', 'chromecast',
        'x88', 'mini', 'tv box', 'tvbox', 'mi box', 'mibox', 'shield'
    ]
    
    # Verificar el nombre amigable
    friendly_name = device.get('friendly_name', '').lower()
    for keyword in android_tv_keywords:
        if keyword in friendly_name:
            return True
    
    # Verificar el modelo
    model_name = device.get('model_name', '').lower()
    for keyword in android_tv_keywords:
        if keyword in model_name:
            return True
    
    return False

def detect_android_tv_devices():
    """Detecta dispositivos Android TV en la red usando pychromecast"""
    print("Iniciando detección de dispositivos Android TV...")
    
    # Primero intentar con discover_android_tv_devices
    devices = discover_android_tv_devices()
    
    # Si no se encontraron dispositivos, intentar con método alternativo
    if not devices:
        print("\nIntentando método alternativo de detección...")
        try:
            # Importar pychromecast y zeroconf si no están ya importados
            try:
                import pychromecast
                from zeroconf import Zeroconf, ServiceBrowser
            except ImportError:
                print("Instalando módulos requeridos...")
                import subprocess
                subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "pychromecast", "zeroconf"])
                import pychromecast
                from zeroconf import Zeroconf, ServiceBrowser
            
            # Clase para escuchar eventos de zeroconf
            class CastListener:
                def __init__(self):
                    self.devices = []
                
                def add_service(self, zc, type_name, name):
                    info = zc.get_service_info(type_name, name)
                    if info:
                        friendly_name = ''
                        model_name = ''
                        try:
                            if b'fn' in info.properties:
                                friendly_name = info.properties[b'fn'].decode('utf-8')
                            if b'md' in info.properties:
                                model_name = info.properties[b'md'].decode('utf-8')
                        except:
                            pass
                        
                        # Obtener la dirección IP y puerto
                        host = ''
                        if info.parsed_addresses():
                            host = info.parsed_addresses()[0]
                        
                        device = {
                            'host': host,
                            'port': info.port,
                            'friendly_name': friendly_name or name.split('.')[0],
                            'model_name': model_name
                        }
                        self.devices.append(device)
                        print(f"Encontrado: {device['friendly_name']} - {device['host']}:{device['port']}")
                
                # Método de actualización (requerido por zeroconf)
                def update_service(self, zc, type_name, name):
                    pass
                
                # Método de eliminación (requerido por zeroconf)
                def remove_service(self, zc, type_name, name):
                    pass
            
            zc = Zeroconf()
            listener = CastListener()
            browser = ServiceBrowser(zc, "_googlecast._tcp.local.", listener)
            
            print("Buscando dispositivos durante 10 segundos...")
            time.sleep(10)  # Esperar 10 segundos para descubrir dispositivos
            
            zc.close()
            devices = listener.devices
        except Exception as e:
            print(f"Error en método alternativo: {e}")
    
    # Filtrar solo dispositivos Android TV
    android_tv_devices = []
    for device in devices:
        if is_android_tv_device(device):
            android_tv_devices.append(device)
    
    return android_tv_devices

def discover_android_tv_devices():
    """Descubre dispositivos Chromecast/Android TV en la red"""
    devices = []
    
    try:
        # Usar pychromecast para descubrir dispositivos
        import pychromecast
        from pychromecast.discovery import discover_chromecasts
        from pychromecast.controllers.media import MediaController
        
        print("Iniciando descubrimiento de dispositivos...")
        
        # Descubrir dispositivos Chromecast
        services, browser = discover_chromecasts()
        
        # Esperar a que se descubran los dispositivos
        print("Esperando a que se descubran los dispositivos (5 segundos)...")
        time.sleep(5)  # Aumentado a 5 segundos para dar más tiempo
        
        # Procesar los dispositivos descubiertos
        for service in services:
            try:
                # Obtener información del servicio
                ip = service[1]
                port = service[2]
                friendly_name = service[3].get('fn', 'Desconocido')
                model_name = service[3].get('md', '')
                uuid = service[3].get('id', '')
                
                print(f"Dispositivo encontrado: {friendly_name} ({ip}:{port})")
                
                # Crear un objeto de dispositivo
                device = {
                    'host': ip,
                    'port': port,
                    'friendly_name': friendly_name,
                    'model_name': model_name,
                    'uuid': uuid
                }
                
                # Verificar si es un dispositivo Android TV
                if is_android_tv_device(device):
                    print(f"  - Identificado como Android TV/Chromecast")
                    devices.append(device)
                else:
                    print(f"  - No parece ser un dispositivo Android TV/Chromecast")
            except Exception as e:
                print(f"Error al procesar dispositivo: {e}")
        
        # Detener el navegador de servicios
        browser.stop_discovery()
        
        # Si no encontramos dispositivos, intentar con get_chromecasts directamente
        if not devices:
            print("\nIntentando método alternativo de descubrimiento...")
            try:
                chromecasts, browser = pychromecast.get_chromecasts()
                time.sleep(3)  # Esperar a que se descubran los dispositivos
                
                for cc in chromecasts:
                    try:
                        # Intentar conectar al dispositivo
                        cc.wait(timeout=3)
                        
                        device = {
                            'host': cc.host,
                            'port': cc.port,
                            'friendly_name': cc.device.friendly_name,
                            'model_name': cc.model_name,
                            'uuid': cc.device.uuid
                        }
                        
                        print(f"Dispositivo conectado: {device['friendly_name']} ({device['host']}:{device['port']})")
                        devices.append(device)
                    except Exception as e:
                        print(f"Error al conectar con dispositivo: {e}")
                
                browser.stop_discovery()
            except Exception as e:
                print(f"Error en método alternativo: {e}")
    except Exception as e:
        print(f"Error al descubrir dispositivos: {e}")
    
    return devices

def update_devices_json(android_tv_devices):
    """Actualiza el archivo devices.json con los dispositivos Android TV encontrados"""
    if not android_tv_devices:
        print("No se encontraron dispositivos Android TV para actualizar")
        return False
    
    # Cargar el archivo devices.json actual
    devices_data = load_devices()
    
    # Buscar dispositivos con nombres similares a "X88MiNi13TV" o "x88mini13"
    target_names = ["x88mini13", "x88mini", "x88", "mini13"]
    
    # Verificar si ya existe un dispositivo con nombre similar
    device_updated = False
    
    # Crear copia de seguridad del archivo devices.json antes de modificarlo
    backup_file = f"devices_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    try:
        with open(DEVICES_FILE, "r", encoding="utf-8") as src, open(backup_file, "w", encoding="utf-8") as dst:
            dst.write(src.read())
        print(f"Copia de seguridad creada: {backup_file}")
    except Exception as e:
        print(f"No se pudo crear copia de seguridad: {e}")
    
    # Primero, buscar específicamente el dispositivo X88MiNi13TV
    x88_device = None
    for device in android_tv_devices:
        device_name = device.get('friendly_name', '').lower()
        if any(name in device_name for name in target_names) or \
           any(name in device.get('model_name', '').lower() for name in target_names):
            x88_device = device
            break
    
    # Si encontramos el dispositivo X88MiNi13TV, actualizarlo primero
    if x88_device:
        # Buscar si ya existe un dispositivo con nombre similar en devices.json
        found = False
        for i, existing_device in enumerate(devices_data['devices']):
            if any(name in existing_device['name'].lower() for name in target_names):
                # Actualizar el dispositivo existente
                old_ip = devices_data['devices'][i]['ip']
                old_port = devices_data['devices'][i]['port']
                devices_data['devices'][i]['ip'] = x88_device['host']
                devices_data['devices'][i]['port'] = x88_device['port']
                print(f"Actualizado dispositivo {existing_device['name']}:")
                print(f"  - IP anterior: {old_ip}:{old_port}")
                print(f"  - IP nueva: {x88_device['host']}:{x88_device['port']}")
                found = True
                device_updated = True
                break
        
        # Si no se encontró un dispositivo existente, agregar uno nuevo
        if not found:
            new_device = {
                "name": x88_device.get('friendly_name', 'X88MiNi13TV'),
                "ip": x88_device['host'],
                "port": x88_device['port'],
                "endpoint": "/"
            }
            devices_data['devices'].append(new_device)
            print(f"Agregado nuevo dispositivo: {new_device['name']} ({x88_device['host']}:{x88_device['port']})")
            device_updated = True
    else:
        # Si no encontramos específicamente X88MiNi13TV, procesar todos los dispositivos
        for device in android_tv_devices:
            device_name = device.get('friendly_name', '').lower()
            
            # Verificar si este dispositivo parece ser un Android TV Box
            is_android_tv = any(name in device_name for name in target_names) or \
                           any(name in device.get('model_name', '').lower() for name in target_names) or \
                           'android tv' in device_name or 'android tv' in device.get('model_name', '').lower()
            
            if is_android_tv:
                # Verificar que el puerto esté abierto (si es posible)
                port_open = True
                try:
                    port_open = is_port_open(device['host'], device['port'])
                except:
                    # Si no podemos verificar, asumimos que está abierto
                    pass
                
                if port_open:
                    # Buscar si ya existe un dispositivo con nombre similar
                    found = False
                    for i, existing_device in enumerate(devices_data['devices']):
                        if any(name in existing_device['name'].lower() for name in target_names):
                            # Actualizar el dispositivo existente
                            old_ip = devices_data['devices'][i]['ip']
                            old_port = devices_data['devices'][i]['port']
                            devices_data['devices'][i]['ip'] = device['host']
                            devices_data['devices'][i]['port'] = device['port']
                            print(f"Actualizado dispositivo {existing_device['name']}:")
                            print(f"  - IP anterior: {old_ip}:{old_port}")
                            print(f"  - IP nueva: {device['host']}:{device['port']}")
                            found = True
                            device_updated = True
                            break
                    
                    # Si no se encontró un dispositivo existente, agregar uno nuevo
                    if not found:
                        new_device = {
                            "name": device.get('friendly_name', 'Android TV'),
                            "ip": device['host'],
                            "port": device['port'],
                            "endpoint": "/"
                        }
                        devices_data['devices'].append(new_device)
                        print(f"Agregado nuevo dispositivo: {new_device['name']} ({device['host']}:{device['port']})")
                        device_updated = True
    
    # Guardar los cambios en el archivo devices.json
    if device_updated:
        save_devices(devices_data)
        return True
    else:
        print("No se encontraron dispositivos Android TV que coincidan con los criterios de búsqueda")
        return False

def main():
    """Función principal"""
    print("Buscando dispositivos Android TV en la red...")
    
    # Intentar descubrir dispositivos Chromecast/Android TV usando pychromecast
    android_tv_devices = detect_android_tv_devices()
    
    # Si no encontramos dispositivos con pychromecast, intentar con zeroconf directamente
    if not android_tv_devices:
        print("No se encontraron dispositivos con pychromecast, intentando con zeroconf directamente...")
        try:
            import zeroconf
            import time
            from zeroconf import ServiceBrowser, Zeroconf
            
            class CastListener:
                def __init__(self):
                    self.devices = []
                
                def add_service(self, zc, type_name, name):
                    info = zc.get_service_info(type_name, name)
                    if info:
                        friendly_name = ''
                        model_name = ''
                        try:
                            if b'fn' in info.properties:
                                friendly_name = info.properties[b'fn'].decode('utf-8')
                            if b'md' in info.properties:
                                model_name = info.properties[b'md'].decode('utf-8')
                        except:
                            pass
                        
                        # Obtener la dirección IP y puerto
                        host = ''
                        if info.parsed_addresses():
                            host = info.parsed_addresses()[0]
                        
                        device = {
                            'host': host,
                            'port': info.port,
                            'friendly_name': friendly_name or name.split('.')[0],
                            'model_name': model_name
                        }
                        self.devices.append(device)
                        print(f"Encontrado: {device['friendly_name']} - {device['host']}:{device['port']}")
                
                # Método de actualización (requerido por zeroconf)
                def update_service(self, zc, type_name, name):
                    pass
                
                # Método de eliminación (requerido por zeroconf)
                def remove_service(self, zc, type_name, name):
                    pass
            
            zc = Zeroconf()
            listener = CastListener()
            browser = ServiceBrowser(zc, "_googlecast._tcp.local.", listener)
            
            print("Buscando dispositivos durante 10 segundos...")
            time.sleep(10)  # Esperar 10 segundos para descubrir dispositivos
            
            zc.close()
            android_tv_devices = listener.devices
        except Exception as e:
            print(f"Error al usar zeroconf directamente: {e}")
    
    if not android_tv_devices:
        print("\n❌ No se encontraron dispositivos Android TV en la red")
        print("Asegúrese de que su dispositivo Android TV esté encendido y conectado a la misma red.")
        input("\nPresione Enter para salir...")
        return
    
    # Mostrar los dispositivos encontrados
    print(f"\nSe encontraron {len(android_tv_devices)} dispositivos compatibles")
    for i, device in enumerate(android_tv_devices, 1):
        print(f"{i}. {device.get('friendly_name', 'Desconocido')} - {device['host']}:{device['port']}")
    
    # Actualizar el archivo devices.json
    if update_devices_json(android_tv_devices):
        print("\n✅ Actualización completada con éxito")
        print("\nAhora puede ejecutar lisperver5.py y el dispositivo Android TV")
        print("será detectado correctamente.")
        
        # Actualizar también el archivo trusted_cast_devices.json si existe
        if os.path.exists(TRUSTED_DEVICES_FILE):
            try:
                # Implementación básica para actualizar trusted_cast_devices.json
                with open(TRUSTED_DEVICES_FILE, "r", encoding="utf-8") as f:
                    trusted_data = json.load(f)
                
                # Actualizar los dispositivos encontrados
                for device in android_tv_devices:
                    device_id = device.get('uuid', '')
                    if device_id and device_id not in trusted_data:
                        trusted_data[device_id] = device.get('friendly_name', 'Android TV')
                
                with open(TRUSTED_DEVICES_FILE, "w", encoding="utf-8") as f:
                    json.dump(trusted_data, f, indent=2)
                
                print("Archivo trusted_cast_devices.json actualizado correctamente")
            except Exception as e:
                logger.error(f"Error al actualizar {TRUSTED_DEVICES_FILE}: {e}")
    else:
        print("\n❌ No se realizaron actualizaciones en los archivos de configuración")

if __name__ == "__main__":
    main()
    input("\nPresione Enter para salir...")