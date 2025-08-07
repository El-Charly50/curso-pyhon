# -*- coding: utf-8 -*-
import re
import os

def extract_iptv_and_combo():
    # Archivos de entrada y salida
    input_file = 'hits.txt'
    iptv_output = 'listas.txt'
    combo_output = 'combo.txt'

    # Expresiones regulares
    # URLs con username/user y password/pass en cualquier parte
    iptv_pattern = r'(?:http|https|rtmp|rtsp)://[^\s]*(?:username|user)=[^\s&]+&(?:password|pass)=[^\s&]+[^\s]*'
    # Para user y pass (formatos username=...&password=... o user=...&pass=...)
    combo_pattern = r'(?:username|user)=([^&]+)&(?:password|pass)=([^&\s]+)'

    # Verificar si hits.txt existe
    if not os.path.exists(input_file):
        print(f"Error: El archivo {input_file} no existe en la carpeta actual")
        return

    # Leer hits.txt
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            content = f.read()
        print(f"Contenido de {input_file}:\n{content[:1000]}")  # Imprime los primeros 1000 caracteres para depuración
    except Exception as e:
        print(f"Error al leer {input_file}: {e}")
        return

    # Extraer listas IPTV
    iptv_lists = re.findall(iptv_pattern, content)
    print(f"URLs encontradas: {iptv_lists}")  # Depuración: muestra las URLs encontradas

    # Extraer combinaciones user:pass
    combos = re.findall(combo_pattern, content)
    print(f"Combinaciones encontradas: {combos}")  # Depuración: muestra las combinaciones encontradas

    # Guardar listas IPTV en listas.txt (modo append)
    if iptv_lists:
        try:
            with open(iptv_output, 'a', encoding='utf-8') as f:
                for url in iptv_lists:
                    f.write(url + '\n')
            print(f"Se agregaron {len(iptv_lists)} listas IPTV a {iptv_output}")
        except Exception as e:
            print(f"Error al escribir en {iptv_output}: {e}")

    # Guardar combinaciones en combo.txt (modo append)
    if combos:
        try:
            with open(combo_output, 'a', encoding='utf-8') as f:
                for user, passwd in combos:
                    f.write(f"{user}:{passwd}\n")
            print(f"Se agregaron {len(combos)} combinaciones a {combo_output}")
        except Exception as e:
            print(f"Error al escribir en {combo_output}: {e}")

    # Eliminar duplicados en listas.txt
    try:
        if os.path.exists(iptv_output):
            with open(iptv_output, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            # Eliminar duplicados manteniendo el orden (los más recientes al final)
            seen = set()
            unique_lines = [line for line in lines if not (line.strip() in seen or seen.add(line.strip()))]
            with open(iptv_output, 'w', encoding='utf-8') as f:
                f.writelines(unique_lines)
            print(f"Se eliminaron duplicados en {iptv_output}. Entradas únicas: {len(unique_lines)}")
        else:
            print(f"{iptv_output} no existe, no se eliminaron duplicados")
    except Exception as e:
        print(f"Error al eliminar duplicados en {iptv_output}: {e}")

    # Eliminar duplicados en combo.txt
    try:
        if os.path.exists(combo_output):
            with open(combo_output, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            # Eliminar duplicados manteniendo el orden (los más recientes al final)
            seen = set()
            unique_lines = [line for line in lines if not (line.strip() in seen or seen.add(line.strip()))]
            with open(combo_output, 'w', encoding='utf-8') as f:
                f.writelines(unique_lines)
            print(f"Se eliminaron duplicados en {combo_output}. Entradas únicas: {len(unique_lines)}")
        else:
            print(f"{combo_output} no existe, no se eliminaron duplicados")
    except Exception as e:
        print(f"Error al eliminar duplicados en {combo_output}: {e}")

if __name__ == "__main__":
    extract_iptv_and_combo()
