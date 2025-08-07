# -*- coding: utf-8 -*-
import pychromecast
from zeroconf import ServiceBrowser, Zeroconf, ServiceListener
import logging
import time
import json
import os
import sys

# Configurar logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Rutas de archivos
DEVICES_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "devices.json")
TRUSTED_DEVICES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trusted_cast_devices.json")

class ZeroconfListener(ServiceListener):
    def __init__(self, devices):
        self.devices = devices

    def update_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        self.add_service(zc, type_, name)

    def remove_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        logger.info(f"Servicio eliminado: {name}")
        self.devices[:] = [d for d in self.devices if d.get('service_name') != name]

    def add_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        try:
            info = zc.get_service_info(type_, name)
            if info:
                ip_address = info.parsed_addresses()[0] if info.addresses else 'Unknown'
                properties = {k.decode('utf-8'): v.decode('utf-8') if isinstance(v, bytes) else v for k, v in info.properties.items()}
                device_info = {
                    'uuid': properties.get('id', 'Unknown'),
                    'friendly_name': properties.get('fn', 'Unknown'),
                    'model_name': properties.get('md', 'Unknown'),
                    'host': ip_address,
                    'port': info.port,
                    'service_name': name
                }
                logger.info(f"Servicio encontrado: {device_info['friendly_name']} ({device_info['model_name']}, {device_info['host']}:{device_info['port']})")
                self.devices[:] = [d for d in self.devices if d.get('uuid') != device_info['uuid']]
                self.devices.append(device_info)
            else:
                logger.warning(f"No se pudo obtener info para {name}")
        except Exception as e:
            logger.error(f"Error al procesar servicio {name}: {e}")

def discover_chromecasts():
    devices = []
    logger.info("Iniciando descubrimiento de dispositivos Chromecast/Android TV...")
    zeroconf = Zeroconf()
    listener = ZeroconfListener(devices)
    browser = ServiceBrowser(zeroconf, "_googlecast._tcp.local.", listener)
    time.sleep(15)  # Esperar 15 segundos para el descubrimiento
    zeroconf.close()
    return devices

def test_cast_connection(device_info):
    try:
        # Intentar conectar al dispositivo para verificar que es un Chromecast válido
        chromecast = pychromecast.get_chromecast_from_host(
            (device_info['host'], device_info['port'], device_info['uuid'], device_info['model_name'], device_info['friendly_name'])
        )
        chromecast.wait(timeout=5)
        logger.info(f"Conexión exitosa a {device_info['friendly_name']} ({device_info['host']}:{device_info['port']})")
        return True
    except Exception as e:
        logger.error(f"Error al conectar con {device_info['friendly_name']} ({device_info['host']}:{device_info['port']}): {e}")
        return False

def load_devices_json():
    if os.path.exists(DEVICES_JSON):
        try:
            with open(DEVICES_JSON, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error al cargar devices.json: {e}")
            return {"devices": []}
    return {"devices": []}

def save_devices_json(data):
    try:
        with open(DEVICES_JSON, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        logger.info(f"Archivo devices.json actualizado correctamente")
    except Exception as e:
        logger.error(f"Error al guardar devices.json: {e}")

def load_trusted_devices():
    if os.path.exists(TRUSTED_DEVICES_FILE):
        try:
            with open(TRUSTED_DEVICES_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error al cargar trusted_cast_devices.json: {e}")
            return []
    return []

def save_trusted_devices(devices):
    try:
        with open(TRUSTED_DEVICES_FILE, "w", encoding="utf-8") as f:
            json.dump(devices, f, indent=2)
        logger.info(f"Archivo trusted_cast_devices.json actualizado correctamente")
    except Exception as e:
        logger.error(f"Error al guardar trusted_cast_devices.json: {e}")

def update_device_in_json(device_name, new_ip, new_port):
    devices_data = load_devices_json()
    
    # Buscar el dispositivo por nombre
    device_found = False
    for device in devices_data.get("devices", []):
        if device.get("name", "").lower() == device_name.lower():
            device_found = True
            old_ip = device.get("ip", "")
            old_port = device.get("port", 0)
            
            if old_ip != new_ip or old_port != new_port:
                device["ip"] = new_ip
                device["port"] = new_port
                logger.info(f"Dispositivo '{device_name}' actualizado: IP {old_ip} -> {new_ip}, Puerto {old_port} -> {new_port}")
            else:
                logger.info(f"Dispositivo '{device_name}' ya tiene la IP y puerto correctos")
    
    # Si no se encontró, agregar como nuevo dispositivo
    if not device_found:
        new_device = {
            "name": device_name,
            "ip": new_ip,
            "port": new_port,
            "endpoint": "/"
        }
        devices_data.setdefault("devices", []).append(new_device)
        logger.info(f"Nuevo dispositivo '{device_name}' agregado con IP {new_ip} y puerto {new_port}")
    
    # Guardar cambios
    save_devices_json(devices_data)

def main():
    print("Buscando dispositivos Chromecast/Android TV en la red...")
    devices = discover_chromecasts()
    
    if not devices:
        print("No se encontraron dispositivos Chromecast/Android TV en la red.")
        return
    
    # Filtrar dispositivos que son realmente Chromecast o Android TV
    valid_devices = []
    for device in devices:
        if any(x in (device.get('model_name', '').lower() + device.get('friendly_name', '').lower())
               for x in ['chromecast', 'android tv', 'google tv', 'google cast']):
            # Verificar conexión
            if test_cast_connection(device):
                valid_devices.append(device)
    
    if not valid_devices:
        print("No se encontraron dispositivos Chromecast/Android TV válidos en la red.")
        return
    
    # Mostrar dispositivos encontrados
    print("\nDispositivos Chromecast/Android TV encontrados:")
    for i, device in enumerate(valid_devices, 1):
        print(f"{i}. {device['friendly_name']} ({device['model_name']}) - {device['host']}:{device['port']}")
    
    # Actualizar trusted_cast_devices.json
    trusted = load_trusted_devices()
    nuevos = []
    for d in valid_devices:
        if not any(td.get('host') == d['host'] and td.get('port') == d['port'] for td in trusted):
            nuevos.append(d)
    
    if nuevos:
        trusted.extend(nuevos)
        save_trusted_devices(trusted)
        print(f"\nSe agregaron {len(nuevos)} dispositivos nuevos a trusted_cast_devices.json")
    
    # Buscar dispositivo X88MiNi13TV o similar
    android_tv_devices = [d for d in valid_devices if 'x88' in d['friendly_name'].lower() or 'mini' in d['friendly_name'].lower()]
    
    if android_tv_devices:
        for device in android_tv_devices:
            device_name = device['friendly_name']
            simplified_name = ''.join(c.lower() for c in device_name if c.isalnum())
            
            # Actualizar en devices.json
            update_device_in_json(simplified_name, device['host'], device['port'])
            print(f"\nDispositivo '{device_name}' actualizado en devices.json con IP {device['host']} y puerto {device['port']}")
    else:
        # Si no encontramos un dispositivo específico con 'x88' o 'mini', preguntar al usuario
        print("\nNo se encontró automáticamente un dispositivo X88MiNi13TV.")
        print("Seleccione el número del dispositivo que desea configurar como X88MiNi13TV:")
        
        try:
            selection = int(input("Número (0 para cancelar): "))
            if 1 <= selection <= len(valid_devices):
                device = valid_devices[selection-1]
                device_name = "x88mini13"
                update_device_in_json(device_name, device['host'], device['port'])
                print(f"\nDispositivo '{device_name}' actualizado en devices.json con IP {device['host']} y puerto {device['port']}")
            elif selection == 0:
                print("Operación cancelada.")
            else:
                print("Selección inválida.")
        except ValueError:
            print("Entrada inválida. Debe ingresar un número.")

if __name__ == "__main__":
    try:
        main()
        print("\nProceso completado. Presione Enter para salir...")
        input()
    except Exception as e:
        logger.error(f"Error en la ejecución: {e}")
        print(f"\nError: {e}")
        print("Presione Enter para salir...")
        input()