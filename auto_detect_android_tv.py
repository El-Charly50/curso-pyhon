# -*- coding: utf-8 -*-
import json
import os
import logging
import time
import socket
import pychromecast
from zeroconf import Zeroconf

# Configuración de logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('auto_detect_android_tv')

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

def load_trusted_devices():
    """Carga el archivo trusted_cast_devices.json"""
    if os.path.exists(TRUSTED_DEVICES_FILE):
        try:
            with open(TRUSTED_DEVICES_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error al cargar {TRUSTED_DEVICES_FILE}: {e}")
            return []
    return []

def save_trusted_devices(devices):
    """Guarda el archivo trusted_cast_devices.json"""
    try:
        with open(TRUSTED_DEVICES_FILE, "w", encoding="utf-8") as f:
            json.dump(devices, f, indent=2)
        logger.info(f"Archivo {TRUSTED_DEVICES_FILE} actualizado correctamente")
        return True
    except Exception as e:
        logger.error(f"Error al guardar {TRUSTED_DEVICES_FILE}: {e}")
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
        logger.error(f"Error al verificar puerto {port} en {host}: {e}")
        return False

def detect_android_tv_devices():
    """Detecta dispositivos Android TV en la red usando pychromecast"""
    logger.info("Iniciando detección de dispositivos Android TV...")
    devices_found = []
    zc = None
    browser = None
    
    try:
        # Método 1: Usando pychromecast.get_chromecasts()
        chromecasts, browser = pychromecast.get_chromecasts(timeout=15)  # Aumentar timeout para mejor detección
        
        for cc in chromecasts:
            try:
                # Intentar conectar para verificar que es un dispositivo válido
                cc.wait(timeout=10)  # Aumentar timeout para conexión
                
                # Crear objeto de información del dispositivo
                device_info = {
                    'uuid': str(cc.uuid),
                    'friendly_name': cc.name if cc.name else "Dispositivo desconocido",
                    'model_name': cc.model_name if cc.model_name else "Android TV",
                    'host': cc.host,
                    'port': cc.port
                }
                
                # Verificar si tenemos información válida
                if not device_info['host'] or device_info['host'] == 'Unknown':
                    # Intentar extraer la IP del UUID si es posible
                    try:
                        if '-' in str(cc.uuid):
                            potential_ip = str(cc.uuid).split('-')[0]
                            if potential_ip.count('.') == 3:  # Parece una dirección IP
                                device_info['host'] = potential_ip
                                logger.info(f"Extraída IP {potential_ip} del UUID para {device_info['friendly_name']}")
                    except Exception as ip_err:
                        logger.warning(f"No se pudo extraer IP del UUID: {ip_err}")
                
                # Verificar si el nombre contiene información sobre el modelo
                if 'x88' in device_info['friendly_name'].lower() and device_info['model_name'] == "Android TV":
                    device_info['model_name'] = "X88 Android TV Box"
                
                # Solo añadir dispositivos con información válida
                if device_info['host'] and device_info['host'] != 'Unknown' and device_info['port']:
                    devices_found.append(device_info)
                    logger.info(f"Dispositivo encontrado: {device_info['friendly_name']} - {device_info['model_name']} ({device_info['host']}:{device_info['port']})")
                else:
                    logger.warning(f"Dispositivo con información incompleta: {device_info['friendly_name']} - Falta IP o puerto")
            except Exception as e:
                logger.warning(f"No se pudo conectar a {cc.name}: {e}")
        
        # Método 2: Buscar servicios específicos de Android TV usando Zeroconf directamente
        logger.info("Buscando dispositivos Android TV adicionales con Zeroconf...")
        zc = Zeroconf()
        
        # Buscar servicios que contengan 'x88' o 'android' en el nombre
        try:
            from zeroconf import ServiceBrowser, ServiceStateChange
            import socket
            
            android_tv_devices = []
            
            def on_service_state_change(zeroconf, service_type, name, state_change):
                if state_change == ServiceStateChange.Added:
                    try:
                        info = zeroconf.get_service_info(service_type, name, timeout=10)
                        if info:
                            if any(x in name.lower() for x in ['x88', 'android', 'tv', 'box']):
                                # Extraer IP y puerto
                                addresses = info.parsed_addresses()
                                if addresses:
                                    host = addresses[0]
                                    port = info.port
                                    
                                    # Crear objeto de dispositivo
                                    device_info = {
                                        'uuid': name,
                                        'friendly_name': name.split('.')[0],
                                        'model_name': "Android TV",
                                        'host': host,
                                        'port': port
                                    }
                                    
                                    # Verificar si ya existe este dispositivo
                                    if not any(d['host'] == host and d['port'] == port for d in android_tv_devices):
                                        android_tv_devices.append(device_info)
                                        logger.info(f"Zeroconf: Dispositivo encontrado: {device_info['friendly_name']} ({host}:{port})")
                    except Exception as e:
                        logger.warning(f"Error al procesar servicio Zeroconf {name}: {e}")
            
            # Buscar servicios Chromecast y otros servicios comunes de Android TV
            service_types = ["_googlecast._tcp.local.", "_androidtvremote._tcp.local.", "_http._tcp.local."]
            browsers = []
            
            for service_type in service_types:
                browsers.append(ServiceBrowser(zc, service_type, handlers=[on_service_state_change]))
            
            # Esperar un tiempo para que se descubran los servicios
            time.sleep(10)
            
            # Añadir los dispositivos encontrados a la lista principal
            for device in android_tv_devices:
                if not any(d['host'] == device['host'] and d['port'] == device['port'] for d in devices_found):
                    devices_found.append(device)
        except Exception as zc_err:
            logger.warning(f"Error en la búsqueda Zeroconf: {zc_err}")
        
        # Detener el browser de pychromecast
        if browser:
            pychromecast.discovery.stop_discovery(browser)
        
    except Exception as e:
        logger.error(f"Error en la detección de dispositivos: {e}")
    finally:
        # Asegurar que los recursos se cierren correctamente
        try:
            if browser:
                pychromecast.discovery.stop_discovery(browser)
        except Exception as e:
            logger.warning(f"Error al detener browser: {e}")
            
        try:
            if zc:
                zc.close()
        except Exception as e:
            logger.warning(f"Error al cerrar Zeroconf: {e}")
    
    # Registrar resumen de dispositivos encontrados
    if devices_found:
        logger.info(f"Total de dispositivos encontrados: {len(devices_found)}")
        for i, device in enumerate(devices_found):
            logger.info(f"  {i+1}. {device.get('friendly_name')} - {device.get('model_name')} ({device.get('host')}:{device.get('port')})")
    else:
        logger.warning("No se encontraron dispositivos Android TV")
    
    return devices_found

def update_devices_json(android_tv_devices):
    """Actualiza el archivo devices.json con los dispositivos Android TV encontrados"""
    if not android_tv_devices:
        logger.warning("No se encontraron dispositivos Android TV para actualizar")
        return False
    
    # Cargar el archivo devices.json actual
    devices_data = load_devices()
    
    # Buscar dispositivos con nombres similares a "X88MiNi13TV" o "x88mini13"
    target_names = ["x88mini13", "x88mini", "x88", "mini13"]
    
    # Verificar si ya existe un dispositivo con nombre similar
    device_updated = False
    
    for device in android_tv_devices:
        device_name = device['friendly_name'].lower()
        
        # Verificar si este dispositivo parece ser un Android TV Box
        is_android_tv = any(name in device_name for name in target_names) or \
                       any(name in device.get('model_name', '').lower() for name in target_names)
        
        if is_android_tv:
            # Verificar que el puerto 8009 esté abierto (puerto típico de Chromecast)
            if is_port_open(device['host'], device['port']):
                # Buscar si ya existe un dispositivo con nombre similar
                found = False
                for i, existing_device in enumerate(devices_data['devices']):
                    if any(name in existing_device['name'].lower() for name in target_names):
                        # Actualizar el dispositivo existente
                        devices_data['devices'][i]['ip'] = device['host']
                        devices_data['devices'][i]['port'] = device['port']
                        logger.info(f"Actualizado dispositivo {existing_device['name']} con nueva IP: {device['host']}:{device['port']}")
                        found = True
                        device_updated = True
                        break
                
                # Si no se encontró un dispositivo existente, agregar uno nuevo
                if not found:
                    new_device = {
                        "name": device['friendly_name'],
                        "ip": device['host'],
                        "port": device['port'],
                        "endpoint": "/"
                    }
                    devices_data['devices'].append(new_device)
                    logger.info(f"Agregado nuevo dispositivo: {device['friendly_name']} ({device['host']}:{device['port']})")
                    device_updated = True
    
    # Guardar los cambios en el archivo devices.json
    if device_updated:
        save_devices(devices_data)
        
        # También actualizar trusted_cast_devices.json
        trusted_devices = load_trusted_devices()
        
        # Agregar dispositivos Android TV a la lista de confianza si no existen
        for device in android_tv_devices:
            if not any(td['host'] == device['host'] and td['port'] == device['port'] for td in trusted_devices):
                trusted_devices.append(device)
                logger.info(f"Agregado dispositivo a trusted_cast_devices.json: {device['friendly_name']}")
        
        save_trusted_devices(trusted_devices)
        return True
    else:
        logger.warning("No se encontraron dispositivos Android TV que coincidan con los criterios de búsqueda")
        return False

def auto_detect_and_update():
    """Función principal para detectar y actualizar automáticamente"""
    logger.info("Iniciando detección automática de dispositivos Android TV...")
    
    # Detectar dispositivos Android TV
    android_tv_devices = detect_android_tv_devices()
    
    if android_tv_devices:
        logger.info(f"Se encontraron {len(android_tv_devices)} dispositivos compatibles")
        # Actualizar el archivo devices.json
        if update_devices_json(android_tv_devices):
            logger.info("Actualización completada con éxito")
            return True
        else:
            logger.warning("No se realizaron actualizaciones en los archivos de configuración")
            return False
    else:
        logger.warning("No se encontraron dispositivos Android TV en la red")
        return False

# Si se ejecuta como script independiente
if __name__ == "__main__":
    print("Iniciando detección automática de dispositivos Android TV...")
    result = auto_detect_and_update()
    if result:
        print("✅ Actualización completada con éxito")
    else:
        print("❌ No se pudo actualizar la configuración")