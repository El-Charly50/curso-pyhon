import sys
import subprocess

def instalar_si_falta(modulo, paquete=None):
    try:
        __import__(modulo)
    except ImportError:
        paquete = paquete or modulo
        print(f"Instalando {paquete}...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", paquete])

# Instala los módulos necesarios
instalar_si_falta("vlc", "python-vlc")
instalar_si_falta("requests")

# tkinter suele venir instalado, pero si falla, muestra un mensaje
try:
    import tkinter
except ImportError:
    print("tkinter no está instalado. Por favor instálalo manualmente.")
    sys.exit(1)

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import vlc
import os
import re
import requests
import time

PASTEL_BG = "#f8fafc"
PASTEL_BTN = "#a7c7e7"
PASTEL_BTN2 = "#f7cac9"
PASTEL_BTN3 = "#b5ead7"
PASTEL_BTN4 = "#ffdac1"
PASTEL_BTN_TXT = "#444"

class RoundedButton(ttk.Button):
    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        style = ttk.Style()
        style_name = "Rounded.TButton"
        style.configure(style_name,
                        foreground=PASTEL_BTN_TXT,
                        background=PASTEL_BTN,
                        borderwidth=0,
                        focusthickness=3,
                        focuscolor='none',
                        font=("Arial", 11, "bold"),
                        padding=8)
        self.config(style=style_name)

class IPTVPlayer:
    def __init__(self, master):
        self.master = master
        master.title("Laboratoryo Python")
        master.geometry("1000x550")
        master.configure(bg=PASTEL_BG)

        # --- Fondo degradado en el frame principal ---
        self.gradient_canvas = tk.Canvas(master, width=1000, height=550, highlightthickness=0)
        self.gradient_canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.draw_gradient(self.gradient_canvas, "#f8fafc", "#b5ead7")

        self.instance = vlc.Instance()
        self.player = self.instance.media_player_new()

        self.channels_by_category = {}
        self.current_channel_name = tk.StringVar(value="Ningún canal cargado")
        self.current_time_str = tk.StringVar(value="00:00:00")
        self.total_time_str = tk.StringVar(value="00:00:00")
        self.is_fullscreen = False

        # --- Controles Superiores (URL, Cargar, etc.) ---
        self.top_controls_frame = tk.Frame(master)
        self.top_controls_frame.pack(side=tk.TOP, fill=tk.X, padx=10, pady=5)

        tk.Label(self.top_controls_frame, text="URL M3U/M3U8:").pack(side=tk.LEFT, padx=5)
        self.url_entry = tk.Entry(self.top_controls_frame, width=70)
        self.url_entry.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)

        # Ejemplo de botón redondeado y pastel
        self.exit_button = RoundedButton(master, text="Salir", command=self.on_closing)
        self.exit_button.place(relx=1.0, rely=0.0, x=-20, y=20, anchor="ne")

        # Cambia los botones principales a RoundedButton
        # Ejemplo:
        # tk.Button(self.top_controls_frame, text="Cargar URL", command=self.load_url).pack(...)
        # Cambia por:
        RoundedButton(self.top_controls_frame, text="Cargar URL", command=self.load_url).pack(side=tk.LEFT, padx=5)
        RoundedButton(self.top_controls_frame, text="Abrir Archivo M3U", command=self.load_file).pack(side=tk.LEFT, padx=5)

        # --- Frame Principal: Treeview de Canales y Área de Video ---
        self.main_frame = tk.Frame(master)
        self.main_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=10, pady=5)

        # Panel izquierdo para el Treeview de canales
        self.treeview_frame = tk.Frame(self.main_frame, width=350, bg="lightgray")
        self.treeview_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        self.treeview_frame.pack_propagate(False)

        tk.Label(self.treeview_frame, text="Canales por Categoría:", font=("Arial", 10, "bold")).pack(side=tk.TOP, pady=5)

        # Treeview para los canales con Scrollbar
        self.tree = ttk.Treeview(self.treeview_frame)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.tree_scrollbar = ttk.Scrollbar(self.treeview_frame, orient="vertical", command=self.tree.yview)
        self.tree_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.configure(yscrollcommand=self.tree_scrollbar.set)

        self.tree.heading("#0", text="Categorías / Canales", anchor="w")
        self.tree.bind("<<TreeviewSelect>>", self.on_channel_select)

        # Frame para el video
        self.video_frame = tk.Frame(self.main_frame, bg="black")
        self.video_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        self.set_vlc_window()
        # Bind de doble clic al frame de video para pantalla completa
        self.video_frame.bind("<Double-Button-1>", self.toggle_fullscreen)

        # --- Controles de Reproducción y Progreso ---
        self.playback_controls_frame = tk.Frame(master)
        self.playback_controls_frame.pack(side=tk.TOP, fill=tk.X, padx=10, pady=5)

        # Barra de progreso
        self.progress_slider = ttk.Scale(self.playback_controls_frame, from_=0, to=1000, orient="horizontal", command=self.set_position)
        self.progress_slider.pack(side=tk.TOP, fill=tk.X, expand=True)
        self.progress_slider.bind("<ButtonRelease-1>", self.on_slider_release)

        # Etiquetas de tiempo
        self.time_labels_frame = tk.Frame(self.playback_controls_frame)
        self.time_labels_frame.pack(side=tk.TOP, fill=tk.X)
        tk.Label(self.time_labels_frame, textvariable=self.current_time_str).pack(side=tk.LEFT)
        tk.Label(self.time_labels_frame, textvariable=self.total_time_str).pack(side=tk.RIGHT)

        # Botones de avance/retroceso
        self.seek_buttons_frame = tk.Frame(self.playback_controls_frame)
        self.seek_buttons_frame.pack(side=tk.TOP, pady=5)
        tk.Button(self.seek_buttons_frame, text="<< 10s", command=lambda: self.seek(-10)).pack(side=tk.LEFT, padx=5)
        tk.Button(self.seek_buttons_frame, text="Reproducir/Pausar", command=self.toggle_play_pause).pack(side=tk.LEFT, padx=5)
        tk.Button(self.seek_buttons_frame, text="Detener", command=self.stop).pack(side=tk.LEFT, padx=5)
        tk.Button(self.seek_buttons_frame, text="10s >>", command=lambda: self.seek(10)).pack(side=tk.LEFT, padx=5)

        # --- Controles Inferiores (Volumen, Audio, Subtítulos, Info) ---
        self.bottom_controls_frame = tk.Frame(master)
        self.bottom_controls_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=5)

        # Control de Volumen
        tk.Label(self.bottom_controls_frame, text="Volumen:").pack(side=tk.LEFT, padx=(20, 5))
        self.volume_slider = ttk.Scale(self.bottom_controls_frame, from_=0, to=100, orient="horizontal", command=self.set_volume, length=100)
        self.volume_slider.set(70)
        self.player.audio_set_volume(70)
        self.volume_slider.pack(side=tk.LEFT, padx=5)

        # Selección de Pista de Audio
        tk.Label(self.bottom_controls_frame, text="Audio:").pack(side=tk.LEFT, padx=(20, 5))
        self.audio_track_var = tk.StringVar()
        self.audio_track_combobox = ttk.Combobox(self.bottom_controls_frame, textvariable=self.audio_track_var, state="readonly", width=15)
        self.audio_track_combobox.pack(side=tk.LEFT, padx=5)
        self.audio_track_combobox.bind("<<ComboboxSelected>>", self.on_audio_track_select)

        # Selección de Pista de Subtítulos
        tk.Label(self.bottom_controls_frame, text="Subtítulos:").pack(side=tk.LEFT, padx=(20, 5))
        self.subtitle_track_var = tk.StringVar()
        self.subtitle_track_combobox = ttk.Combobox(self.bottom_controls_frame, textvariable=self.subtitle_track_var, state="readonly", width=15)
        self.subtitle_track_combobox.pack(side=tk.LEFT, padx=5)
        self.subtitle_track_combobox.bind("<<ComboboxSelected>>", self.on_subtitle_track_select)

        # Etiqueta de Canal Actual
        tk.Label(self.bottom_controls_frame, textvariable=self.current_channel_name, font=("Arial", 10, "italic")).pack(side=tk.RIGHT, padx=5)

        # --- Botón de Pantalla Completa en la Esquina Inferior Derecha ---
        # Este botón ahora permanecerá visible, incluso en fullscreen.
        # Asegúrate de que no se superponga con los controles inferiores cuando no esté en fullscreen.
        # Ajustamos 'y' para que esté justo por encima del borde inferior en modo ventana.
        self.fullscreen_button = tk.Button(master, text="[ ]", font=("Arial", 12, "bold"), command=self.toggle_fullscreen)
        self.fullscreen_button.place(relx=1.0, rely=1.0, x=-50, y=-50, anchor="se") 

        self.playing = False
        self.master.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.update_playback_info()

    def set_vlc_window(self):
        if os.sys.platform == "linux":
            self.player.set_xwindow(self.video_frame.winfo_id())
        elif os.sys.platform == "win32":
            self.player.set_hwnd(self.video_frame.winfo_id())
        elif os.sys.platform == "darwin":
            self.player.set_drawable(self.video_frame.winfo_id())

    def parse_m3u(self, content):
        self.channels_by_category = {"Sin Categoría": []}
        lines = content.splitlines()
        current_name = "Unknown Channel"
        current_group = "Sin Categoría"

        for line in lines:
            line = line.strip()
            if line.startswith("#EXTINF:"):
                name_match = re.search(r'#EXTINF:.*,(.+)', line)
                if name_match:
                    current_name = name_match.group(1).strip()
                else:
                    current_name = "Unknown Channel"

                group_match = re.search(r'group-title="([^"]+)"', line)
                if group_match:
                    current_group = group_match.group(1).strip()
                else:
                    current_group = "Sin Categoría"

                if current_group not in self.channels_by_category:
                    self.channels_by_category[current_group] = []

            elif line.startswith("http") or line.startswith("https://"):
                if current_name != "Unknown Channel":
                    self.channels_by_category[current_group].append({"name": current_name, "url": line})
                
                current_name = "Unknown Channel"
                current_group = "Sin Categoría"

        self.update_channel_treeview()

    def update_channel_treeview(self):
        self.tree.delete(*self.tree.get_children())

        if not self.channels_by_category:
            self.tree.insert("", "end", text="No hay canales para mostrar.")
            self.current_channel_name.set("Ningún canal cargado")
            return

        sorted_categories = sorted(self.channels_by_category.keys())

        for category in sorted_categories:
            if self.channels_by_category[category]:
                category_id = self.tree.insert("", "end", text=category, open=False)
                for channel in self.channels_by_category[category]:
                    self.tree.insert(category_id, "end", text=channel["name"], values=[channel["url"]])
        
        self.current_channel_name.set("Selecciona un canal para reproducir.")

    def load_url(self):
        url = self.url_entry.get()
        if not url:
            messagebox.showwarning("Advertencia", "Por favor, introduce una URL.")
            return

        try:
            if url.endswith(('.m3u8', '.ts', '.mp4', '.mov', '.avi', '.mkv', '.webm')):
                self.channels_by_category = {"Stream Directo": [{"name": os.path.basename(url), "url": url}]}
                self.update_channel_treeview()
                self.current_channel_name.set(self.channels_by_category["Stream Directo"][0]["name"])
                self.play_media(url)
            else:
                response = requests.get(url, timeout=15)
                response.raise_for_status()
                self.parse_m3u(response.text)
                total_channels = sum(len(v) for v in self.channels_by_category.values())
                if total_channels > 0:
                    messagebox.showinfo("Éxito", f"Lista M3U cargada. Se encontraron {total_channels} canales en {len(self.channels_by_category)} categorías.")
                else:
                    messagebox.showwarning("Advertencia", "La URL M3U fue cargada, pero no se encontraron canales válidos.")

        except requests.exceptions.RequestException as e:
            messagebox.showerror("Error de Red", f"No se pudo cargar la URL: {e}\nVerifica tu conexión o la URL.")
            self.channels_by_category = {}
            self.update_channel_treeview()
        except Exception as e:
            messagebox.showerror("Error", f"Error inesperado al cargar la URL: {e}")
            self.channels_by_category = {}
            self.update_channel_treeview()

    def load_file(self):
        file_path = filedialog.askopenfilename(
            filetypes=[("Archivos M3U", "*.m3u"), ("Archivos M3U8", "*.m3u8"), ("Todos los archivos", "*.*")]
        )
        if file_path:
            self.url_entry.delete(0, tk.END)
            self.url_entry.insert(0, file_path)
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                self.parse_m3u(content)
                total_channels = sum(len(v) for v in self.channels_by_category.values())
                if total_channels > 0:
                    messagebox.showinfo("Éxito", f"Archivo M3U cargado. Se encontraron {total_channels} canales en {len(self.channels_by_category)} categorías.")
                else:
                    messagebox.showwarning("Advertencia", "El archivo M3U fue cargado, pero no se encontraron canales válidos.")
            except Exception as e:
                messagebox.showerror("Error", f"No se pudo leer el archivo: {e}")
                self.channels_by_category = {}
                self.update_channel_treeview()

    def on_channel_select(self, event):
        selected_item_id = self.tree.selection()
        if not selected_item_id:
            return

        item = self.tree.item(selected_item_id)
        
        if self.tree.parent(selected_item_id[0]) == "":
            return

        channel_url = item['values'][0]
        channel_name = item['text']

        if channel_url:
            self.current_channel_name.set(f"Reproduciendo: {channel_name}")
            self.play_media(channel_url)
        else:
            self.current_channel_name.set("No se encontró URL para este canal.")

    def play_media(self, media_url):
        try:
            if self.player.is_playing():
                self.player.stop()

            media = self.instance.media_new(media_url)
            self.player.set_media(media)
            
            if self.player.play() == -1:
                messagebox.showerror("Error", "No se pudo iniciar la reproducción. URL de stream inválida o no accesible.")
                self.playing = False
                self.reset_playback_controls()
            else:
                self.playing = True
                print(f"Reproduciendo: {media_url}")
                self.master.after(500, self.update_media_info) 

        except Exception as e:
            messagebox.showerror("Error de Reproducción", f"Ocurrió un error al intentar reproducir: {e}")
            self.playing = False
            self.reset_playback_controls()

    def toggle_play_pause(self):
        if self.player.get_media() is None:
            messagebox.showwarning("Advertencia", "No hay ningún medio cargado para reproducir.")
            return

        if self.player.is_playing():
            self.player.pause()
            self.playing = False
            print("Pausado.")
        else:
            self.player.play()
            self.playing = True
            print("Reanudado.")

    def stop(self):
        self.player.stop()
        self.playing = False
        self.current_channel_name.set("Reproducción detenida.")
        self.reset_playback_controls()
        print("Detenido.")

    def set_volume(self, value):
        volume = int(float(value))
        self.player.audio_set_volume(volume)

    def set_position(self, value):
        pass

    def on_slider_release(self, event):
        if self.player.get_media() and self.player.get_length() > 0:
            position = float(self.progress_slider.get()) / 1000.0
            self.player.set_position(position)
            print(f"Buscando a posición: {position:.2f}")

    def seek(self, seconds):
        if self.player.get_media() and self.player.get_length() > 0:
            current_time_ms = self.player.get_time()
            new_time_ms = current_time_ms + (seconds * 1000)
            
            total_length_ms = self.player.get_length()
            if new_time_ms < 0:
                new_time_ms = 0
            elif new_time_ms > total_length_ms:
                new_time_ms = total_length_ms

            self.player.set_time(new_time_ms)
            print(f"Saltando {seconds} segundos. Nuevo tiempo: {self.format_time(new_time_ms)}")

    def format_time(self, ms):
        if ms < 0:
            return "00:00:00"
        seconds = ms // 1000
        h = seconds // 3600
        m = (seconds % 3600) // 60
        s = seconds % 60
        return f"{h:02}:{m:02}:{s:02}"

    def update_playback_info(self):
        if self.player.get_media() and self.player.is_playing():
            length_ms = self.player.get_length()
            current_time_ms = self.player.get_time()

            self.current_time_str.set(self.format_time(current_time_ms))
            self.total_time_str.set(self.format_time(length_ms))

            if length_ms > 0:
                position = current_time_ms / length_ms * 1000
                self.progress_slider.set(position)
                self.progress_slider.config(state="normal")
            else:
                self.progress_slider.set(0)
                self.progress_slider.config(state="disabled")

        else:
            self.progress_slider.set(0)
            self.progress_slider.config(state="disabled")
            self.current_time_str.set("00:00:00")
            self.total_time_str.set("00:00:00")
            
        self.master.after(1000, self.update_playback_info)

    def update_media_info(self):
        self.update_audio_tracks()
        self.update_subtitle_tracks()

    def update_audio_tracks(self):
        audio_tracks = self.player.audio_get_track_description()
        
        if audio_tracks:
            track_options = [(name, track_id) for track_id, name in audio_tracks]
            self.audio_track_combobox['values'] = [name for name, _ in track_options]
            self.audio_track_combobox.track_map = {name: track_id for name, track_id in track_options}
            
            current_track_id = self.player.audio_get_track()
            for name, track_id in track_options:
                if track_id == current_track_id:
                    self.audio_track_var.set(name)
                    break
            else:
                self.audio_track_var.set("Auto")
            self.audio_track_combobox.config(state="readonly")
        else:
            self.audio_track_combobox['values'] = ["No disponible"]
            self.audio_track_var.set("No disponible")
            self.audio_track_combobox.config(state="disabled")

    def on_audio_track_select(self, event):
        selected_name = self.audio_track_var.get()
        if hasattr(self.audio_track_combobox, 'track_map') and selected_name in self.audio_track_combobox.track_map:
            track_id = self.audio_track_combobox.track_map[selected_name]
            self.player.audio_set_track(track_id)
            print(f"Cambiando pista de audio a: {selected_name} (ID: {track_id})")

    def update_subtitle_tracks(self):
        subtitle_tracks = self.player.video_get_spu_description()
        
        if subtitle_tracks:
            track_options = [(name, track_id) for track_id, name in subtitle_tracks]
            self.subtitle_track_combobox['values'] = [name for name, _ in track_options]
            self.subtitle_track_combobox.track_map = {name: track_id for name, track_id in track_options}

            current_track_id = self.player.video_get_spu()
            for name, track_id in track_options:
                if track_id == current_track_id:
                    self.subtitle_track_var.set(name)
                    break
            else:
                self.subtitle_track_var.set("Desactivado")
            self.subtitle_track_combobox.config(state="readonly")
        else:
            self.subtitle_track_combobox['values'] = ["No disponible"]
            self.subtitle_track_var.set("No disponible")
            self.subtitle_track_combobox.config(state="disabled")

    def on_subtitle_track_select(self, event):
        selected_name = self.subtitle_track_var.get()
        if hasattr(self.subtitle_track_combobox, 'track_map') and selected_name in self.subtitle_track_combobox.track_map:
            track_id = self.subtitle_track_combobox.track_map[selected_name]
            self.player.video_set_spu(track_id)
            print(f"Cambiando pista de subtítulos a: {selected_name} (ID: {track_id})")

    def reset_playback_controls(self):
        self.progress_slider.set(0)
        self.progress_slider.config(state="disabled")
        self.current_time_str.set("00:00:00")
        self.total_time_str.set("00:00:00")
        self.audio_track_combobox['values'] = ["No disponible"]
        self.audio_track_var.set("No disponible")
        self.audio_track_combobox.config(state="disabled")
        self.subtitle_track_combobox['values'] = ["No disponible"]
        self.subtitle_track_var.set("No disponible")
        self.subtitle_track_combobox.config(state="disabled")
    
    def toggle_fullscreen(self, event=None):
        self.is_fullscreen = not self.is_fullscreen
        self.master.attributes("-fullscreen", self.is_fullscreen)

        # La lógica de ocultar/mostrar frames solo se aplica si no estamos en fullscreen
        # Esto permite que el botón de fullscreen permanezca visible.
        if self.is_fullscreen:
            # Ocultar todos los otros controles cuando estamos en pantalla completa
            self.top_controls_frame.pack_forget()
            self.treeview_frame.pack_forget()
            self.playback_controls_frame.pack_forget()
            self.bottom_controls_frame.pack_forget()
            
            # Asegurar que el video frame se expande para llenar la pantalla
            self.video_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True) 
        else:
            # Restaurar la visibilidad de los frames y su empaquetado original
            self.top_controls_frame.pack(side=tk.TOP, fill=tk.X, padx=10, pady=5)
            self.treeview_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
            self.playback_controls_frame.pack(side=tk.TOP, fill=tk.X, padx=10, pady=5)
            self.bottom_controls_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=5)
            
            # Reajustar el video frame dentro del main_frame
            self.video_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # Para asegurar que el botón de fullscreen se reajusta correctamente en la esquina
        # no necesitamos place_forget() / place() para el botón si siempre debe estar ahí.
        # Simplemente su posición relativa al tamaño de la ventana lo mantiene en la esquina.
        
        self.master.update_idletasks() # Asegurarse de que la geometría se actualice
        self.set_vlc_window()

    def on_closing(self):
        self.stop()
        self.player.release()
        self.instance.release()
        self.master.destroy()

    def draw_gradient(self, canvas, color1, color2):
        '''Dibuja un degradado vertical en el canvas'''
        width = 1000
        height = 550
        limit = height
        (r1, g1, b1) = canvas.winfo_rgb(color1)
        (r2, g2, b2) = canvas.winfo_rgb(color2)
        r_ratio = float(r2 - r1) / limit
        g_ratio = float(g2 - g1) / limit
        b_ratio = float(b2 - b1) / limit

        for i in range(limit):
            nr = int(r1 + (r_ratio * i))
            ng = int(g1 + (g_ratio * i))
            nb = int(b1 + (b_ratio * i))
            color = "#%04x%04x%04x" % (nr, ng, nb)
            canvas.create_line(0, i, width, i, fill=color, tags=("gradient",))
        canvas.lower("gradient")

if __name__ == "__main__":
    root = tk.Tk()
    app = IPTVPlayer(root)
    root.mainloop()