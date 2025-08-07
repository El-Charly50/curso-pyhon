# -*- coding: utf-8 -*-
import pychromecast
from zeroconf import ServiceBrowser, Zeroconf, ServiceListener
import logging
import time

# Configurar logging
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ZeroconfListener(ServiceListener):
    def __init__(self, devices, known_hosts=None):
        self.devices = devices
        self.known_hosts = known_hosts or []

    def update_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        self.add_service(zc, type_, name)

    def remove_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        logger.info(f"Servicio eliminado: {name}")
        self.devices[:] = [d for d in self.devices if d.get('service_name') != name]

    def add_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        try:
            info = zc.get_service_info(type_, name)
            if info and (not self.known_hosts or info.parsed_addresses()[0] in self.known_hosts):
                properties = {k.decode('utf-8'): v.decode('utf-8') if isinstance(v, bytes) else v for k, v in info.properties.items()}
                device_info = {
                    'uuid': properties.get('id', 'Unknown'),
                    'friendly_name': properties.get('fn', 'Unknown'),
                    'model_name': properties.get('md', 'Unknown'),
                    'host': info.parsed_addresses()[0] if info.addresses else 'Unknown',
                    'port': info.port,
                    'service_name': name
                }
                logger.info(f"Servicio encontrado: {device_info['friendly_name']} ({device_info['model_name']}, {device_info['host']}:{device_info['port']})")
                self.devices[:] = [d for d in self.devices if d.get('uuid') != device_info['uuid']]
                self.devices.append(device_info)
            else:
                logger.warning(f"No se pudo obtener info para {name} o no está en known_hosts")
        except Exception as e:
            logger.error(f"Error al procesar servicio {name}: {e}")

def discover_chromecasts(known_hosts=None):
    devices = []
    logger.info("Iniciando descubrimiento de Chromecast...")
    zeroconf = Zeroconf()
    listener = ZeroconfListener(devices, known_hosts)
    browser = ServiceBrowser(zeroconf, "_googlecast._tcp.local.", listener)
    time.sleep(7)  # Esperar para el descubrimiento
    zeroconf.close()
    return devices

def test_cast(device_info):
    try:
        # Usar get_chromecast_from_host para inicializar Chromecast
        chromecast = pychromecast.get_chromecast_from_host(
            (device_info['host'], device_info['port'], device_info['uuid'], device_info['model_name'], device_info['friendly_name'])
        )
        chromecast.wait(timeout=5)
        logger.info(f"Conectado a {device_info['friendly_name']} ({device_info['host']})")
        
        # Verificar y forzar salida del modo stand-by
        if chromecast.status.is_stand_by:
            logger.warning("Dispositivo en modo stand-by. Intentando activar...")
            chromecast.start_app("CC1AD845")  # Lanzar Default Media Receiver
            time.sleep(15)  # Esperar para la activación
            chromecast.wait()  # Actualizar estado
            if chromecast.status.is_stand_by:
                logger.warning("El dispositivo sigue en modo stand-by. Esto puede afectar la reproducción.")
        
        # Transmitir un stream de prueba (MP4)
        mc = chromecast.media_controller
        test_url = "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4"  # Stream MP4
        mime_type = "video/mp4"
        mc.play_media(
            test_url,
            mime_type,
            title="Prueba Big Buck Bunny",
            stream_type="BUFFERED"
        )
        logger.info(f"Transmitiendo stream de prueba a {device_info['friendly_name']}")
        
        # Monitorear el estado de la reproducción por 60 segundos
        for _ in range(60):  # Intentar durante 60 segundos
            mc.update_status()  # Forzar actualización del estado
            time.sleep(1)
            if mc.status:
                logger.info(f"Estado actual: {mc.status.player_state}, Razón: {mc.status.idle_reason}, Tiempo: {mc.status.current_time}")
                if mc.status.player_state in ["PLAYING", "BUFFERING"]:
                    logger.info(f"Reproducción activa. Estado: {mc.status.player_state}, Tiempo: {mc.status.current_time}")
                elif mc.status.player_state == "IDLE" and mc.status.idle_reason:
                    logger.warning(f"Estado IDLE detectado: {mc.status.idle_reason}")
                    break
            else:
                logger.warning("No se recibió estado del media controller")
        
        # No cerrar la app para permitir reproducción continua
        logger.info("Reproducción en curso. Manteniendo la sesión activa.")
        return True
    except Exception as e:
        logger.error(f"Error al transmitir a Chromecast: {e}")
        return False

def main():
    # Buscar dispositivos con IP conocida
    known_hosts = ["192.168.2.2", "192.168.2.254:80"]  # IP de tu Tv box 1
    devices = discover_chromecasts(known_hosts)
    
    if not devices:
        logger.error("No se encontraron dispositivos Chromecast.")
        print("No se encontraron dispositivos Chromecast.")
        return
    
    # Mostrar dispositivos encontrados
    for device in devices:
        print(f"Dispositivo: {device['friendly_name']} ({device['model_name']}, {device['host']}:{device['port']})")
    
    # Probar la transmisión al primer dispositivo
    if devices:
        print(f"Probando transmisión a {devices[0]['friendly_name']}...")
        success = test_cast(devices[0])
        if success:
            print("¡Transmisión iniciada! La reproducción continúa en el dispositivo.")
        else:
            print("Fallo en la transmisión.")

if __name__ == "__main__":
    main()
