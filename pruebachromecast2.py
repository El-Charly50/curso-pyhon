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
            if info:
                ip_address = info.parsed_addresses()[0] if info.addresses else 'Unknown'
                # Verificar si la IP está en known_hosts (ignorando el puerto)
                if not self.known_hosts or any(ip_address.startswith(host.split(':')[0]) for host in self.known_hosts):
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
                    logger.warning(f"Dispositivo {name} ({ip_address}) no está en known_hosts")
            else:
                logger.warning(f"No se pudo obtener info para {name}")
        except Exception as e:
            logger.error(f"Error al procesar servicio {name}: {e}")

def discover_chromecasts(known_hosts=None):
    devices = []
    logger.info("Iniciando descubrimiento de Chromecast...")
    zeroconf = Zeroconf()
    listener = ZeroconfListener(devices, known_hosts)
    browser = ServiceBrowser(zeroconf, "_googlecast._tcp.local.", listener)
    time.sleep(10)  # Aumentar tiempo de espera para detectar ambos dispositivos
    zeroconf.close()
    return devices

def test_cast(device_info):
    try:
        # Usar get_chromecast_from_host para inicializar Chromecast
        chromecast = pychromecast.get_chromecast_from_host(
            (device_info['host'], device_info['port'], device_info['uuid'], device_info['model_name'], device_info['friendly_name'])
        )
        chromecast.wait(timeout=5)
        logger.info(f"Conectado a {device_info['friendly_name']} ({device_info['host']}:{device_info['port']})")
        
        # Verificar y forzar salida del modo stand-by
        if chromecast.status.is_stand_by:
            logger.warning("Dispositivo en modo stand-by. Intentando activar...")
            chromecast.start_app("CC1AD845")  # Default Media Receiver
            time.sleep(5)  # Reducir espera para activación
            chromecast.wait()
            if chromecast.status.is_stand_by:
                logger.warning("El dispositivo sigue en modo stand-by. Esto puede afectar la reproducción.")
        
        # Transmitir un stream de prueba (MP4)
        mc = chromecast.media_controller
        test_url = "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4"
        mime_type = "video/mp4"
        mc.play_media(
            test_url,
            mime_type,
            title="Prueba Big Buck Bunny",
            stream_type="BUFFERED"
        )
        logger.info(f"Transmitiendo stream de prueba a {device_info['friendly_name']}")
        
        # Monitorear el estado de la reproducción por 30 segundos
        for _ in range(30):
            mc.update_status()
            time.sleep(1)
            if mc.status:
                logger.info(f"Estado actual: {mc.status.player_state}, Razón: {mc.status.idle_reason}, Tiempo: {mc.status.current_time}")
                if mc.status.player_state in ["PLAYING", "BUFFERING"]:
                    logger.info(f"Reproducción activa en {device_info['friendly_name']}. Estado: {mc.status.player_state}, Tiempo: {mc.status.current_time}")
                    break
                elif mc.status.player_state == "IDLE" and mc.status.idle_reason:
                    logger.warning(f"Estado IDLE detectado en {device_info['friendly_name']}: {mc.status.idle_reason}")
                    break
            else:
                logger.warning(f"No se recibió estado del media controller para {device_info['friendly_name']}")
        
        # No cerrar la app para mantener la reproducción
        logger.info(f"Reproducción en curso en {device_info['friendly_name']}. Manteniendo la sesión activa.")
        return chromecast, True
    except Exception as e:
        logger.error(f"Error al transmitir a Chromecast {device_info['friendly_name']}: {e}")
        return None, False

def main():
    # Buscar dispositivos con IPs conocidas
    known_hosts = ["192.168.2.2", "192.168.2.254"]  # IPs sin puertos
    devices = discover_chromecasts(known_hosts)
    
    if not devices:
        logger.error("No se encontraron dispositivos Chromecast.")
        print("No se encontraron dispositivos Chromecast.")
        return
    
    # Mostrar dispositivos encontrados
    print("Dispositivos encontrados:")
    for device in devices:
        print(f"Dispositivo: {device['friendly_name']} ({device['model_name']}, {device['host']}:{device['port']})")
    
    # Probar la transmisión a todos los dispositivos
    active_casts = []
    for device in devices:
        print(f"\nProbando transmisión a {device['friendly_name']}...")
        chromecast, success = test_cast(device)
        if success:
            print(f"¡Transmisión iniciada en {device['friendly_name']}!")
            active_casts.append(chromecast)
        else:
            print(f"Fallo en la transmisión a {device['friendly_name']}.")
    
    # Mantener las sesiones activas por 60 segundos para observar la reproducción
    if active_casts:
        print("\nManteniendo sesiones activas. Presiona Ctrl+C para detener.")
        try:
            time.sleep(60)
        except KeyboardInterrupt:
            print("\nDeteniendo transmisiones...")
        finally:
            for chromecast in active_casts:
                if chromecast:
                    chromecast.quit_app()
                    logger.info(f"Sesión cerrada para {chromecast.cast_info.friendly_name}")

if __name__ == "__main__":
    main()
