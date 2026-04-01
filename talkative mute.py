import tkinter as tk
import customtkinter as ctk
import pyttsx3
import sounddevice as sd
import soundfile as sf
import edge_tts
import asyncio
import os
import threading
import time
import io
import subprocess
import keyboard # Yeni kütüphane

# --- Modern Tasarım Paleti ---
BG_COLOR = "#050505"
CARD_BG = "#0f0f0f"
ACCENT_BLUE = "#3b82f6"
TEXT_MAIN = "#ffffff"
TEXT_MUTED = "#a0a0a0"
BORDER_COLOR = "#1f1f1f"

ctk.set_appearance_mode("dark")

class QuickInputWindow(ctk.CTkToplevel):
    def __init__(self, parent, on_submit):
        super().__init__(parent)
        self.on_submit = on_submit
        
        # Pencere Özellikleri (Küçük ve Şık)
        self.title("")
        self.geometry("450x80+500+400") # Ekranın ortasına yakın
        self.overrideredirect(True) # Title bar gizle (Modern görünüm)
        self.attributes("-topmost", True) # Her zaman üstte
        self.configure(fg_color=CARD_BG)
        
        # Çerçeve
        self.frame = ctk.CTkFrame(self, border_width=2, border_color=ACCENT_BLUE, fg_color="transparent")
        self.frame.pack(fill="both", expand=True, padx=2, pady=2)

        # Giriş Kutusu
        self.entry = ctk.CTkEntry(self.frame, font=ctk.CTkFont(size=16), 
                                  height=50, placeholder_text="Buraya yazıp Enter'a basın...",
                                  fg_color="transparent", border_width=0, text_color=TEXT_MAIN)
        self.entry.pack(fill="x", padx=15, pady=15)
        
        # Olaylar
        self.entry.bind("<Return>", self.submit)
        self.entry.bind("<Escape>", lambda e: self.destroy())
        
        # Kesin Odaklanma (Windows için zorla odakla)
        self.after(50, self.force_focus)

    def force_focus(self):
        self.lift()
        self.attributes("-topmost", True)
        self.focus_force()
        # CustomTkinter'ın içindeki asıl tkinter entry'sine odaklanalım
        self.entry.focus_set()
        self.entry._entry.focus_set()
        self.entry._entry.focus_force()
        self.grab_set() # Klavye ve fare odağını buraya düğümle

    def submit(self, event=None):
        text = self.entry.get().strip()
        if text:
            self.on_submit(text)
        self.destroy()

class talkativeUltraApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Pencere Ayarları
        self.title("talkative mute")
        self.geometry("1100x750")
        self.minsize(1050, 650)
        self.configure(fg_color=BG_COLOR)
        
        # Değişkenler
        self.output_device_id = 5
        self.current_ultra_voice = "tr-TR-AhmetNeural" 
        self.current_pitch = "+0Hz"
        self.engine = pyttsx3.init()
        self.voices = self.engine.getProperty('voices')
        self.hotkey = "f2" # Varsayılan kısayol
        self.is_listening_hotkey = False

        # Arayüzü İnşa Et
        self.setup_ui()
        self.load_devices()
        
        # Global Kısayolu Kaydet
        self.register_hotkey()

    def setup_ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # --- Sidebar ---
        self.sidebar = ctk.CTkScrollableFrame(self, width=260, corner_radius=0, 
                                              fg_color=CARD_BG, border_width=1, border_color=BORDER_COLOR,
                                              label_text="HIZLI CÜMLELER", label_font=ctk.CTkFont(size=13, weight="bold"))
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        
        phrases = ["Selam, nasılsın?", "Evet, anlıyorum.", "Hayır, maalesef.", "Tamam, bekliyorum.", "Harika!", "Teşekkürler", "Afiyet olsun", "Görüşürüz!", "Sıkıntı yok.", "Seni duyuyorum.", "Neredesin?", "Tamamdır."]
        for i, phrase in enumerate(phrases):
            btn = ctk.CTkButton(self.sidebar, text=phrase, 
                                height=45, corner_radius=10,
                                fg_color="transparent", border_width=1, border_color=BORDER_COLOR,
                                hover_color=ACCENT_BLUE, text_color=TEXT_MAIN,
                                anchor="w",
                                command=lambda p=phrase: self.speak_text(p))
            btn.grid(row=i, column=0, padx=15, pady=6, sticky="ew")

        # --- Ana Panel ---
        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.grid(row=0, column=1, sticky="nsew", padx=40, pady=40)
        self.container.grid_columnconfigure(0, weight=1)
        self.container.grid_rowconfigure(1, weight=1)

        self.header = ctk.CTkLabel(self.container, text="talkative mute", font=ctk.CTkFont(size=28, weight="bold"))
        self.header.grid(row=0, column=0, sticky="w", pady=(0, 30))

        # Kontrol Kartı
        self.controls = ctk.CTkFrame(self.container, fg_color=CARD_BG, corner_radius=16, border_width=1, border_color=BORDER_COLOR)
        self.controls.grid(row=0, column=0, sticky="e", pady=(0, 20))
        
        self.inner_ctrl = ctk.CTkFrame(self.controls, fg_color="transparent")
        self.inner_ctrl.pack(padx=20, pady=15, fill="x")

        # Kısayol Butonu
        self.hotkey_btn = ctk.CTkButton(self.inner_ctrl, text=f"KISAYOL: {self.hotkey.upper()}", 
                                        width=120, height=35, corner_radius=8,
                                        fg_color="#1c1c1c", border_width=1, border_color=ACCENT_BLUE,
                                        command=self.start_listening_hotkey)
        self.hotkey_btn.pack(side="left", padx=5)

        self.device_menu = ctk.CTkOptionMenu(self.inner_ctrl, values=["Yükleniyor..."], width=180, height=35, 
                                             fg_color=BG_COLOR, button_color=ACCENT_BLUE, command=self.on_device_select)
        self.device_menu.pack(side="left", padx=5)

        self.ultra_voice_menu = ctk.CTkOptionMenu(self.inner_ctrl, values=["Erkek (Ahmet)", "Genç Erkek (Kaan)", "Kadın (Emel)", "Kadın (Filiz Tarzı)", "Genç Kız (Büşra)"], 
                                                 width=160, height=35, fg_color=BG_COLOR, button_color=ACCENT_BLUE, command=self.on_ultra_voice_select)
        self.ultra_voice_menu.pack(side="left", padx=5)

        self.ultra_voice_var = tk.BooleanVar(value=True)
        self.ultra_voice_sw = ctk.CTkSwitch(self.inner_ctrl, text="ULTRA SES", progress_color=ACCENT_BLUE, variable=self.ultra_voice_var)
        self.ultra_voice_sw.pack(side="right", padx=15)

        # Kaydıraklar
        self.slider_frame = ctk.CTkFrame(self.controls, fg_color="transparent")
        self.slider_frame.pack(padx=20, pady=(0, 15), fill="x")

        self.pitch_label = ctk.CTkLabel(self.slider_frame, text="TİZLİK: 0", font=ctk.CTkFont(size=11), text_color=TEXT_MUTED)
        self.pitch_label.pack(side="right", padx=(5, 15))
        self.pitch_slider = ctk.CTkSlider(self.slider_frame, from_=-50, to=50, width=110, height=16, command=self.on_pitch_change)
        self.pitch_slider.set(0); self.pitch_slider.pack(side="right", padx=5)

        self.rate_label = ctk.CTkLabel(self.slider_frame, text="HIZ: 100", font=ctk.CTkFont(size=11), text_color=TEXT_MUTED)
        self.rate_label.pack(side="right", padx=(5, 15))
        self.rate_slider = ctk.CTkSlider(self.slider_frame, from_=50, to=200, width=110, height=16, command=self.on_rate_change)
        self.rate_slider.set(100); self.rate_slider.pack(side="right", padx=5)

        # Girdi Alanı
        self.textbox = ctk.CTkTextbox(self.container, corner_radius=20, 
                                      fg_color=CARD_BG, border_width=1, border_color=BORDER_COLOR,
                                      font=ctk.CTkFont(size=18), text_color=TEXT_MAIN,
                                      border_spacing=15)
        self.textbox.grid(row=1, column=0, sticky="nsew", pady=(20, 30))
        self.textbox.insert("0.0", "Type something to speak...")
        self.textbox.bind("<Return>", self.on_enter_pressed)
        
        # Otomatik Odaklanma (Focus) ayarları
        self.after(100, lambda: self.textbox.focus_set())
        self.bind("<FocusIn>", self.on_window_focus)
        
        # Butonlar
        self.footer = ctk.CTkFrame(self.container, fg_color="transparent")
        self.footer.grid(row=2, column=0, sticky="ew")

        self.speak_btn = ctk.CTkButton(self.footer, text="KONUŞ (ENTER)", height=65, corner_radius=12, fg_color=ACCENT_BLUE, 
                                       hover_color="#2563eb", font=ctk.CTkFont(size=20, weight="bold"), command=self.on_speak_click)
        self.speak_btn.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.stop_btn = ctk.CTkButton(self.footer, text="DURDUR", width=120, height=65, corner_radius=12,
                                      fg_color="#330000", border_width=1, border_color="#ef4444", text_color="#ef4444",
                                      font=ctk.CTkFont(size=13, weight="bold"), command=self.stop_speech)
        self.stop_btn.pack(side="left", padx=5)

        self.clear_btn = ctk.CTkButton(self.footer, text="TEMİZLE", width=100, height=65, corner_radius=12, fg_color="transparent", 
                                       border_width=1, border_color=BORDER_COLOR, text_color=TEXT_MUTED, command=lambda: self.textbox.delete("0.0", "end"))
        self.clear_btn.pack(side="right", padx=(5, 0))

        self.status_label = ctk.CTkLabel(self.container, text="Hazır.", text_color=TEXT_MUTED, font=ctk.CTkFont(size=11))
        self.status_label.grid(row=3, column=0, pady=10)

    # --- Kısayol Mantığı ---
    def register_hotkey(self):
        try:
            keyboard.unhook_all()
            keyboard.add_hotkey(self.hotkey, lambda: self.after(0, self.open_quick_input))
        except:
            pass

    def open_quick_input(self):
        # Eğer zaten açıksa kapatıp tekrar açalım (focus için)
        QuickInputWindow(self, self.speak_text)

    def start_listening_hotkey(self):
        self.hotkey_btn.configure(text="TUŞA BASIN...", fg_color="#3b82f6")
        self.is_listening_hotkey = True
        
        # Bir tuşa basılana kadar bekleyen thread
        def listen():
            key = keyboard.read_event(suppress=True)
            if key.event_type == "down":
                self.hotkey = key.name
                self.after(0, self.finish_hotkey_setup)
        
        threading.Thread(target=listen, daemon=True).start()

    def finish_hotkey_setup(self):
        self.hotkey_btn.configure(text=f"KISAYOL: {self.hotkey.upper()}", fg_color="#1c1c1c")
        self.register_hotkey()
        self.is_listening_hotkey = False

    # --- Diğer Fonksiyonlar ---
    def load_devices(self):
        try:
            host_apis = sd.query_hostapis()
            mme_index = next((i for i, api in enumerate(host_apis) if "MME" in api['name'].upper()), 0)
            devices = []
            seen = set()
            for i, dev in enumerate(sd.query_devices()):
                if dev['hostapi'] == mme_index and dev['max_output_channels'] > 0:
                    name = dev['name'].split("(")[0].strip()
                    if name not in seen:
                        devices.append(f"{i}: {name}"); seen.add(name)
            self.device_menu.configure(values=devices)
            for d in devices:
                if "CABLE" in d.upper(): self.device_menu.set(d); self.output_device_id = int(d.split(":")[0]); break
        except Exception as e: print(e)

    def on_window_focus(self, event):
        # Uygulama penceresi her odağa geldiğinde metin girişine odaklan
        self.textbox.focus_set()

    def on_device_select(self, val): self.output_device_id = int(val.split(":")[0])
    def on_ultra_voice_select(self, val):
        if "Erkek (Ahmet)" in val: self.current_ultra_voice = "tr-TR-AhmetNeural"; self.pitch_slider.set(0); self.rate_slider.set(100)
        elif "Genç Erkek" in val: self.current_ultra_voice = "tr-TR-AhmetNeural"; self.pitch_slider.set(25); self.rate_slider.set(105)
        elif "Kadın (Emel)" in val: self.current_ultra_voice = "tr-TR-EmelNeural"; self.pitch_slider.set(0); self.rate_slider.set(100)
        elif "Kadın (Filiz Tarzı)" in val: self.current_ultra_voice = "tr-TR-EmelNeural"; self.pitch_slider.set(-15); self.rate_slider.set(90)
        elif "Genç Kız" in val: self.current_ultra_voice = "tr-TR-EmelNeural"; self.pitch_slider.set(25); self.rate_slider.set(105)
        self.on_pitch_change(self.pitch_slider.get()); self.on_rate_change(self.rate_slider.get())

    def on_pitch_change(self, val): self.current_pitch = f"{int(val):+}Hz"; self.pitch_label.configure(text=f"TİZLİK: {int(val)}")
    def on_rate_change(self, val): self.rate_label.configure(text=f"HIZ: {int(val)}"); self.engine.setProperty('rate', int(val))
    def stop_speech(self):
        try: sd.stop(); self.status_label.configure(text="DURDURULDU.", text_color="#ef4444"); self.speak_btn.configure(state="normal")
        except: pass

    def on_enter_pressed(self, event):
        if not event.state & 0x1: self.on_speak_click(); return "break"

    def on_speak_click(self):
        text = self.textbox.get("0.0", "end-1c").strip()
        if text: self.speak_text(text); self.textbox.delete("0.0", "end")

    def speak_text(self, text):
        def _speak():
            try:
                self.status_label.configure(text="KONUŞULUYOR...", text_color=ACCENT_BLUE); self.speak_btn.configure(state="disabled")
                tmp_mp3 = "talkative.mp3"; tmp_wav = "talkative.wav"
                if self.ultra_voice_var.get():
                    rate_str = f"{int(self.rate_slider.get() - 100):+}%"
                    communicate = edge_tts.Communicate(text, self.current_ultra_voice, rate=rate_str, pitch=self.current_pitch)
                    loop = asyncio.new_event_loop(); asyncio.set_event_loop(loop); loop.run_until_complete(communicate.save(tmp_mp3)); loop.close()
                    subprocess.run(['ffmpeg', '-i', tmp_mp3, '-y', tmp_wav], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
                else: self.engine.save_to_file(text, tmp_wav); self.engine.runAndWait()
                if os.path.exists(tmp_wav):
                    data, fs = sf.read(tmp_wav); sd.play(data, fs, device=self.output_device_id); sd.wait()
                self.status_label.configure(text="HAZIR.", text_color=TEXT_MUTED); self.speak_btn.configure(state="normal")
            except Exception as e:
                self.status_label.configure(text=f"HATA: {str(e)[:40]}...", text_color="#ef4444"); self.speak_btn.configure(state="normal"); print(e)
        threading.Thread(target=_speak, daemon=True).start()

if __name__ == "__main__":
    app = talkativeUltraApp()
    app.mainloop()
