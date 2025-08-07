@echo off
echo ===================================================
echo Instalador y Detector Automatico de Android TV
echo ===================================================
echo.
echo Este script instalara las dependencias necesarias y
echo ejecutara el detector automatico de Android TV.
echo.
echo Asegurese de que su dispositivo Android TV este
echo encendido y conectado a la misma red.
echo.
pause

echo.
echo Instalando dependencias...
echo.
pip install pychromecast zeroconf

echo.
echo Ejecutando detector automatico...
echo.
python detectar_android_tv.py

echo.
echo Proceso completado.
echo.
echo Si el detector encontro su dispositivo Android TV,
echo ahora puede ejecutar lisperver5.py normalmente.
echo.
pause