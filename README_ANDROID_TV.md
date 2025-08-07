# Solución para Detección Automática de Android TV

Este conjunto de scripts permite detectar automáticamente la IP correcta de dispositivos Android TV (como el X88MiNi13TV) y actualizar los archivos de configuración sin intervención del usuario.

## Problema

El reproductor IPTV intenta conectarse a un dispositivo Android TV con la IP incorrecta (192.168.2.254:80), que en realidad corresponde a un router Huawei, lo que causa errores de conexión.

## Solución

Se han creado tres scripts diferentes para resolver este problema:

### 1. Detector Automático (Recomendado)

El script `detectar_android_tv.py` es la solución más sencilla. Detecta automáticamente la IP correcta del dispositivo Android TV y actualiza el archivo `devices.json`.

**Uso:**

1. Asegúrese de que su dispositivo Android TV esté encendido y conectado a la misma red.
2. Ejecute el script:
   ```
   python detectar_android_tv.py
   ```
3. El script buscará dispositivos Android TV en la red y actualizará automáticamente el archivo `devices.json`.
4. Una vez completado, puede ejecutar `lisperver5.py` normalmente.

### 2. Módulo de Detección Automática

El script `auto_detect_android_tv.py` es un módulo que puede ser importado por otros scripts para detectar dispositivos Android TV.

**Uso:**

```python
import auto_detect_android_tv

# Detectar y actualizar automáticamente
auto_detect_android_tv.auto_detect_and_update()
```

### 3. Parche para lisperver5.py

El script `patch_lisperver5.py` modifica el archivo `lisperver5.py` para integrar la detección automática de dispositivos Android TV.

**Uso:**

1. Asegúrese de que `auto_detect_android_tv.py` esté en el mismo directorio que `lisperver5.py`.
2. Ejecute el script:
   ```
   python patch_lisperver5.py
   ```
3. El script creará una copia de seguridad de `lisperver5.py` y aplicará los cambios necesarios.
4. Una vez completado, puede ejecutar `lisperver5.py` normalmente.

## Funcionamiento

Los scripts utilizan la biblioteca `pychromecast` para descubrir dispositivos Chromecast y Android TV en la red. Cuando encuentran un dispositivo que coincide con los criterios (nombre o modelo que contiene "x88mini", "x88", "mini13", etc.), verifican que el puerto esté abierto y actualizan el archivo `devices.json` con la IP y puerto correctos.

## Requisitos

- Python 3.6 o superior
- Bibliotecas: pychromecast, zeroconf (se instalarán automáticamente si no están disponibles)

## Solución de problemas

Si los scripts no detectan su dispositivo Android TV:

1. Asegúrese de que el dispositivo esté encendido y conectado a la misma red.
2. Verifique que el dispositivo sea compatible con el protocolo Chromecast (la mayoría de los Android TV lo son).
3. Intente reiniciar el dispositivo Android TV y ejecutar el script nuevamente.
4. Si el problema persiste, puede editar manualmente el archivo `devices.json` con la IP correcta del dispositivo.

## Notas adicionales

- Los scripts crean copias de seguridad de los archivos antes de modificarlos.
- Si tiene varios dispositivos Android TV, los scripts intentarán detectar todos ellos y actualizar la configuración en consecuencia.
- La detección puede tardar hasta 15 segundos en completarse.