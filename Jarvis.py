import os, sys, json, math, time, random, tempfile, asyncio, threading, webbrowser, datetime, urllib.parse, urllib.request
import psutil, edge_tts, customtkinter as ctk
import speech_recognition as sr
import sounddevice as sd
import numpy as np
import yt_dlp
import imageio_ffmpeg
from PIL import ImageGrab
from playsound3 import playsound
from google import genai
from google.genai import types

CURRENT_VERSION = "1.3"
UPDATE_BASE_URL = "https://githubusercontent.com"
BOOT_PASSWORD = "mark7"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WAKE_SONG_PATH = os.path.join(BASE_DIR, "wakeup.mp3")
DOCS_DIR = os.path.join(os.path.expanduser("~"), "Documents")
MEMORY_FILE = os.path.join(DOCS_DIR, "jarvis_memory.json")
CONFIG_FILE = os.path.join(DOCS_DIR, "jarvis_config.json")
VOICE = "en-GB-RyanNeural"

def load_api_key():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f).get("api_key", "").strip()
        except Exception:
            return ""
    return ""

def save_api_key(key):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump({"api_key": key.strip()}, f, indent=2)

def load_memories():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_memories(memories):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(memories, f, indent=2)

api_key = load_api_key()
client = genai.Client(api_key=api_key) if api_key else None
memories = load_memories()

def build_chat():
    if not client:
        return None
    mem_txt = "\n\nPermanent facts:\n" + "\n".join(f"- {m}" for m in memories) if memories else ""
    cfg = types.GenerateContentConfig(
        system_instruction="You are J.A.R.V.I.S., Tony Stark's AI assistant. Be polite, witty, slightly sarcastic, and helpful. Keep answers brief (1 to 3 sentences) so they sound natural when spoken out loud." + mem_txt
    )
    return client.chats.create(model="gemini-3.5-flash-lite", config=cfg)

chat = build_chat()

class JarvisHUD(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(f"STARK INDUSTRIES // J.A.R.V.I.S. MARK VII [v{CURRENT_VERSION}]")
        self.geometry("1120x700")
        self.minsize(960, 620)
        icon_path = os.path.join(BASE_DIR, "jarvis.ico")
        if os.path.exists(icon_path):
            self.iconbitmap(icon_path)
        ctk.set_appearance_mode("dark")
        self.configure(fg_color="#030811")

        self.boot_stage = "SLEEP"
        self.music_player = None
        self.listening_active = False
        self.is_speaking, self.bulk_mode, self.bulk_count, self.angle = False, False, 0, 0

        self.grid_columnconfigure(0, weight=0, minsize=340)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)

        self.top_bar = ctk.CTkFrame(self, fg_color="#071222", border_color="#005f73", border_width=1, corner_radius=10, height=44)
        self.top_bar.grid(row=0, column=0, columnspan=2, padx=12, pady=(12, 6), sticky="ew")
        self.top_bar.grid_columnconfigure(1, weight=1)

        self.header_left = ctk.CTkLabel(self.top_bar, text="STARK INDUSTRIES // MARK VII NEURAL INTERFACE", font=("Consolas", 13, "bold"), text_color="#00f0ff")
        self.header_left.grid(row=0, column=0, padx=15, pady=8, sticky="w")

        self.clock_label = ctk.CTkLabel(self.top_bar, text="00:00:00  |  CORE: SLEEP", font=("Consolas", 12, "bold"), text_color="#ffd166")
        self.clock_label.grid(row=0, column=2, padx=15, pady=8, sticky="e")

        self.left_frame = ctk.CTkFrame(self, fg_color="#071222", border_color="#005f73", border_width=2, corner_radius=14)
        self.left_frame.grid(row=1, column=0, padx=(12, 6), pady=(6, 12), sticky="nsew")

        self.title_label = ctk.CTkLabel(self.left_frame, text="[ CORE OFFLINE ]", font=("Consolas", 16, "bold"), text_color="#4a6fa5")
        self.title_label.pack(pady=(14, 2))

        self.canvas = ctk.CTkCanvas(self.left_frame, width=270, height=270, bg="#071222", highlightthickness=0, bd=0)
        self.canvas.pack(pady=4)

        self.state_label = ctk.CTkLabel(self.left_frame, text="STATUS: STANDBY LOCK", font=("Consolas", 12, "bold"), text_color="#4a6fa5")
        self.state_label.pack(pady=(0, 8))

        tele_box = ctk.CTkFrame(self.left_frame, fg_color="#040b16", border_color="#0b2948", border_width=1, corner_radius=10)
        tele_box.pack(fill="x", padx=16, pady=6)

        self.cpu_label = ctk.CTkLabel(tele_box, text="CPU CORE LOAD : 0%", font=("Consolas", 11, "bold"), text_color="#7ceeff")
        self.cpu_label.pack(anchor="w", padx=14, pady=(8, 2))
        self.cpu_bar = ctk.CTkProgressBar(tele_box, progress_color="#00f0ff", fg_color="#0d213d", height=8)
        self.cpu_bar.pack(fill="x", padx=14, pady=(0, 6))
        self.cpu_bar.set(0)

        self.ram_label = ctk.CTkLabel(tele_box, text="NEURAL MEMORY : 0%", font=("Consolas", 11, "bold"), text_color="#7ceeff")
        self.ram_label.pack(anchor="w", padx=14, pady=(2, 2))
        self.ram_bar = ctk.CTkProgressBar(tele_box, progress_color="#00b4d8", fg_color="#0d213d", height=8)
        self.ram_bar.pack(fill="x", padx=14, pady=(0, 6))
        self.ram_bar.set(0)

        self.sys_meta = ctk.CTkLabel(tele_box, text="MEMORIES: 0  |  BUILD: v1.3", font=("Consolas", 11), text_color="#4da6ff")
        self.sys_meta.pack(anchor="w", padx=14, pady=(2, 8))

        quick_box = ctk.CTkFrame(self.left_frame, fg_color="transparent")
        quick_box.pack(fill="x", padx=16, pady=(6, 12), side="bottom")
        quick_box.grid_columnconfigure((0, 1), weight=1)

        btn_cfg = {"font": ("Consolas", 11, "bold"), "fg_color": "#0b2545", "hover_color": "#0077b6", "border_color": "#005f73", "border_width": 1, "height": 30}
        ctk.CTkButton(quick_box, text="SCAN SCREEN", command=lambda: self.run_quick("/scan"), **btn_cfg).grid(row=0, column=0, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(quick_box, text="STOP AUDIO", command=lambda: self.run_quick("/stop"), **btn_cfg).grid(row=0, column=1, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(quick_box, text="MEMORIES", command=lambda: self.run_quick("/memory"), **btn_cfg).grid(row=1, column=0, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(quick_box, text="CHECK UPDATE", command=lambda: self.run_quick("/update"), **btn_cfg).grid(row=1, column=1, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(quick_box, text="CLEAR HUD", command=lambda: self.run_quick("/clear"), **btn_cfg).grid(row=2, column=0, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(quick_box, text="LOCK CORE", command=lambda: self.run_quick("/lock"), **btn_cfg).grid(row=2, column=1, padx=3, pady=3, sticky="ew")

        self.right_frame = ctk.CTkFrame(self, fg_color="#071222", border_color="#005f73", border_width=2, corner_radius=14)
        self.right_frame.grid(row=1, column=1, padx=(6, 12), pady=(6, 12), sticky="nsew")
        self.right_frame.grid_rowconfigure(1, weight=1)
        self.right_frame.grid_columnconfigure(0, weight=1)

        console_hdr = ctk.CTkFrame(self.right_frame, fg_color="#040b16", height=32, corner_radius=8)
        console_hdr.grid(row=0, column=0, columnspan=3, padx=12, pady=(12, 0), sticky="ew")
        ctk.CTkLabel(console_hdr, text=">> NEURAL COMMS & TELEMETRY STREAM", font=("Consolas", 11, "bold"), text_color="#48cae4").pack(side="left", padx=12, pady=4)
        ctk.CTkLabel(console_hdr, text="/play  /scan  /feed  /open  /setkey", font=("Consolas", 10), text_color="#4a6fa5").pack(side="right", padx=12, pady=4)

        self.chat_box = ctk.CTkTextbox(self.right_frame, font=("Consolas", 13), fg_color="#040a14", text_color="#d6f9ff", border_color="#0b2948", border_width=1, wrap="word", state="disabled")
        self.chat_box.grid(row=1, column=0, columnspan=3, padx=12, pady=10, sticky="nsew")

        self.entry = ctk.CTkEntry(self.right_frame, placeholder_text="System in sleep mode. Enter wake phrase...", font=("Consolas", 13), fg_color="#040a14", border_color="#005f73", text_color="#ffffff", height=42)
        self.entry.grid(row=2, column=0, padx=(12, 6), pady=(0, 12), sticky="ew")
        self.entry.bind("<Return>", self.handle_enter)

        self.mic_btn = ctk.CTkButton(self.right_frame, text="MIC OFF", font=("Consolas", 12, "bold"), fg_color="#1b263b", hover_color="#0077b6", border_color="#005f73", border_width=1, width=90, height=42, command=self.toggle_listening)
        self.mic_btn.grid(row=2, column=1, padx=(0, 6), pady=(0, 12))

        ctk.CTkButton(self.right_frame, text="TRANSMIT", font=("Consolas", 13, "bold"), fg_color="#0077b6", hover_color="#00b4d8", width=105, height=42, command=self.handle_enter).grid(row=2, column=2, padx=(0, 12), pady=(0, 12))

        self.animate_reactor()
        self.update_telemetry()
        self.log("SYSTEM", f"J.A.R.V.I.S. Mark VII [v{CURRENT_VERSION}] standing by in low-power sleep mode. Enter wake phrase or toggle MIC OFF.")

    def run_quick(self, command_text):
        if self.boot_stage != "ONLINE":
            self.log("SYSTEM", "Unlock the HUD first before using tactical controls.")
            return
        self.entry.delete(0, "end")
        self.entry.insert(0, command_text)
        self.handle_enter()

    def log(self, sender, message):
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self.chat_box.configure(state="normal")
        self.chat_box.insert("end", f"[{ts}] [{sender}] {message}\n\n")
        self.chat_box.see("end")
        self.chat_box.configure(state="disabled")

    def animate_reactor(self):
        self.canvas.delete("all")
        cx, cy = 135, 135
        for deg in range(0, 360, 15):
            rad = math.radians(deg)
            r1 = 122 if deg % 45 == 0 else 126
            r2 = 131
            col = "#00a8cc" if self.boot_stage == "ONLINE" else "#1b365d"
            self.canvas.create_line(cx + r1 * math.cos(rad), cy + r1 * math.sin(rad), cx + r2 * math.cos(rad), cy + r2 * math.sin(rad), fill=col, width=2 if deg % 45 == 0 else 1)

        if self.boot_stage == "SLEEP":
            self.angle = (self.angle + 0.35) % 360
            self.canvas.create_oval(18, 18, 252, 252, outline="#162942", width=3)
            for i in range(10):
                self.canvas.create_arc(34, 34, 236, 236, start=self.angle + (i * 36), extent=22, style="arc", outline="#274c77", width=8)
            self.canvas.create_oval(cx - 40, cy - 40, cx + 40, cy + 40, fill="#111e30", outline="#335c81", width=2)
        elif self.boot_stage in ("AUTH", "KEY_SETUP"):
            self.angle = (self.angle + 3.2) % 360
            self.canvas.create_oval(18, 18, 252, 252, outline="#664d03", width=3)
            for i in range(10):
                self.canvas.create_arc(34, 34, 236, 236, start=self.angle + (i * 36), extent=22, style="arc", outline="#ffd166", width=8)
            for i in range(6):
                self.canvas.create_arc(62, 62, 208, 208, start=-self.angle * 1.4 + (i * 60), extent=35, style="arc", outline="#ffe69c", width=4)
            self.canvas.create_oval(cx - 42, cy - 42, cx + 42, cy + 42, fill="#b58300", outline="#ffe69c", width=2)
        else:
            self.angle = (self.angle + (6.5 if self.is_speaking else 1.6)) % 360
            self.canvas.create_oval(18, 18, 252, 252, outline="#004e64", width=3)
            self.canvas.create_oval(26, 26, 244, 244, outline="#00a8cc", width=1)
            for i in range(10):
                color = "#00f0ff" if self.is_speaking else "#0077b6"
                self.canvas.create_arc(34, 34, 236, 236, start=self.angle + (i * 36), extent=22, style="arc", outline=color, width=9)
            for i in range(6):
                self.canvas.create_arc(60, 60, 210, 210, start=-self.angle * 1.6 + (i * 60), extent=38, style="arc", outline="#48cae4", width=4)
            for b in range(24):
                ang = math.radians(b * 15 + self.angle)
                bar_len = random.randint(4, 18) if self.is_speaking else 3
                r_in = 48
                self.canvas.create_line(cx + r_in * math.cos(ang), cy + r_in * math.sin(ang), cx + (r_in + bar_len) * math.cos(ang), cy + (r_in + bar_len) * math.sin(ang), fill="#00f0ff", width=2)
            pulse = (math.sin(math.radians(self.angle * 4)) * 5) if self.is_speaking else 0
            self.canvas.create_oval(cx - 42 - pulse, cy - 42 - pulse, cx + 42 + pulse, cy + 42 + pulse, fill="#00b4d8", outline="#90e0ef", width=2)
            self.canvas.create_oval(cx - 25 - pulse * 0.5, cy - 25 - pulse * 0.5, cx + 25 + pulse * 0.5, cy + 25 + pulse * 0.5, fill="#e0fbfc", outline="")
        self.after(30, self.animate_reactor)

    def update_telemetry(self):
        cpu, ram = psutil.cpu_percent(interval=None), psutil.virtual_memory().percent
        now_str = datetime.datetime.now().strftime("%I:%M:%S %p")
        self.clock_label.configure(text=f"{now_str}  |  STAGE: {self.boot_stage}")
        self.cpu_label.configure(text=f"CPU CORE LOAD : {cpu:.0f}%")
        self.cpu_bar.set(cpu / 100)
        self.ram_label.configure(text=f"NEURAL MEMORY : {ram:.0f}%")
        self.ram_bar.set(ram / 100)
        self.sys_meta.configure(text=f"MEMORIES: {len(memories)}  |  BUILD: v{CURRENT_VERSION}")
        self.after(1000, self.update_telemetry)

    def toggle_listening(self):
        self.listening_active = not self.listening_active
        if self.listening_active:
            self.mic_btn.configure(text="MIC LIVE", fg_color="#0077b6")
            self.log("MIC", "Voice recognition active. Speak clearly into your microphone.")
            threading.Thread(target=self._listen_loop, daemon=True).start()
        else:
            self.mic_btn.configure(text="MIC OFF", fg_color="#1b263b")
            self.log("MIC", "Voice recognition muted.")

    def _listen_loop(self):
        recognizer = sr.Recognizer()
        fs = 16000
        try:
            while self.listening_active:
                if self.is_speaking:
                    time.sleep(0.2)
                    continue
                rec = sd.rec(int(4 * fs), samplerate=fs, channels=1, dtype="int16")
                sd.wait()
                if not self.listening_active or self.is_speaking:
                    continue
                if np.abs(rec).mean() < 120:
                    continue
                audio_data = sr.AudioData(rec.tobytes(), fs, 2)
                try:
                    spoken = recognizer.recognize_google(audio_data)
                    if spoken:
                        self.after(0, lambda t=spoken: self._inject_voice_command(t))
                except sr.UnknownValueError:
                    continue
                except Exception as e:
                    self.after(0, lambda err=str(e): self.log("MIC ERROR", err))
        except Exception as e:
            self.listening_active = False
            self.after(0, lambda: self.mic_btn.configure(text="MIC OFF", fg_color="#1b263b"))
            self.after(0, lambda err=str(e): self.log("MIC ERROR", f"Microphone error: {err}"))

    def _inject_voice_command(self, text):
        self.entry.delete(0, "end")
        self.entry.insert(0, text)
        self.handle_enter()

    def play_music(self, raw_request):
        self.state_label.configure(text="STATUS: SEARCHING AUDIO...", text_color="#00f0ff")
        def _worker():
            search_query = raw_request
            try:
                if self.music_player:
                    try:
                        self.music_player.stop()
                    except Exception:
                        pass
                if client:
                    ai_pick = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=f"User asked to play: '{raw_request}'. Reply with ONLY the exact Song Name - Artist Name to search on a music player (no quotes, no extra words). If they asked for 'something like' an artist, pick a real popular song in that exact style."
                    )
                    if ai_pick.text and len(ai_pick.text.strip()) < 80:
                        search_query = ai_pick.text.strip()

                ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
                temp_base = os.path.join(tempfile.gettempdir(), f"jarvis_song_{int(time.time())}")
                ydl_opts = {
                    "format": "bestaudio/best",
                    "outtmpl": temp_base + ".%(ext)s",
                    "ffmpeg_location": ffmpeg_exe,
                    "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}],
                    "quiet": True,
                    "noplaylist": True,
                }
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(f"scsearch1:{search_query}", download=True)
                    entries = info.get("entries") or []
                    if not entries:
                        raise RuntimeError("No playable audio track found.")
                    title = entries[0].get("title", search_query)
                mp3_path = temp_base + ".mp3"
                self.after(0, lambda t=title: self.jarvis_say(f"Now playing {t}, sir."))
                self.music_player = playsound(mp3_path, block=False)
                self.after(0, lambda: self.state_label.configure(text="STATUS: PLAYING MEDIA", text_color="#00f0ff"))
            except Exception as e:
                self.after(0, lambda err=str(e): self.log("AUDIO ERROR", err))
                self.after(0, lambda q=search_query: self.jarvis_say(f"Opening {q} on YouTube in your browser, sir."))
                yt_url = "https://youtube.com" + urllib.parse.quote_plus(search_query)
                webbrowser.open(yt_url)
                self.after(0, lambda: self.state_label.configure(text="STATUS: STANDBY", text_color="#00a8cc"))
        threading.Thread(target=_worker, daemon=True).start()

    def check_for_updates(self, silent=False):
        def _worker():
            try:
                req = urllib.request.urlopen(f"{UPDATE_BASE_URL}/version.txt", timeout=5)
                latest = req.read().decode("utf-8").strip()
                if latest and latest != CURRENT_VERSION:
                    self.after(0, lambda v=latest: self.jarvis_say(f"System update {v} detected, sir. Downloading new neural core now."))
                    code_data = urllib.request.urlopen(f"{UPDATE_BASE_URL}/Jarvis.py", timeout=10).read()
                    with open(os.path.abspath(__file__), "wb") as f:
                        f.write(code_data)
                    self.after(1500, lambda: self.jarvis_say("Update installed. Rebooting J.A.R.V.I.S. interface."))
                    self.after(3000, lambda: os.execl(sys.executable, sys.executable, *sys.argv))
                elif not silent:
                    self.after(0, lambda: self.jarvis_say(f"All systems are up to date on version {CURRENT_VERSION}, sir."))
            except Exception as e:
                if not silent:
                    self.after(0, lambda err=str(e): self.log("UPDATE ERROR", err))
                    self.after(0, lambda: self.jarvis_say("Unable to reach Stark update servers right now, sir."))
        threading.Thread(target=_worker, daemon=True).start()

    def jarvis_say(self, text):
        clean_text = text.replace("*", "").strip()
        self.log("J.A.R.V.I.S.", clean_text)
        threading.Thread(target=self._speak_thread, args=(clean_text,), daemon=True).start()

    def _speak_thread(self, text):
        self.is_speaking = True
        if self.boot_stage == "ONLINE":
            self.after(0, lambda: self.state_label.configure(text="STATUS: VOCALIZING", text_color="#00f0ff"))
        temp_path = os.path.join(tempfile.gettempdir(), f"jarvis_{threading.get_ident()}.mp3")
        try:
            async def _gen():
                await edge_tts.Communicate(text, VOICE, rate="+5%").save(temp_path)
            asyncio.run(_gen())
            playsound(temp_path)
            if os.path.exists(temp_path):
                os.remove(temp_path)
        except Exception as e:
            self.after(0, lambda: self.log("VOICE ERROR", str(e)))
        finally:
            self.is_speaking = False
            if self.boot_stage == "ONLINE":
                self.after(0, lambda: self.state_label.configure(text="STATUS: STANDBY", text_color="#00a8cc"))

    def configure_key(self, new_key):
        global api_key, client, chat
        api_key = new_key.strip()
        save_api_key(api_key)
        client = genai.Client(api_key=api_key)
        chat = build_chat()

    def unlock_hud(self):
        if not api_key:
            self.boot_stage = "KEY_SETUP"
            self.state_label.configure(text="STATUS: API KEY REQUIRED", text_color="#ffd166")
            self.entry.configure(show="*", border_color="#ffd166", placeholder_text="Paste your Gemini API key here...")
            self.log("SETUP", "Get a free API key from Google AI Studio (https://google.com) and paste it below.")
            self.jarvis_say("Neural core unlinked, sir. Please paste your Google AI Studio API key to complete initialization.")
            return

        self.boot_stage = "ONLINE"
        self.top_bar.configure(border_color="#00d8ff")
        self.left_frame.configure(border_color="#00d8ff")
        self.right_frame.configure(border_color="#00d8ff")
        self.title_label.configure(text="[ CORE ONLINE ]", text_color="#00f0ff")
        self.state_label.configure(text="STATUS: STANDBY", text_color="#00a8cc")
        self.entry.configure(show="", border_color="#00d8ff", placeholder_text="Enter command or speak to J.A.R.V.I.S...")
        if os.path.exists(WAKE_SONG_PATH):
            try:
                self.music_player = playsound(WAKE_SONG_PATH, block=False)
            except Exception as e:
                self.log("AUDIO ERROR", str(e))
        self.after(1500, lambda: self.jarvis_say(f"Welcome home, sir. Version {CURRENT_VERSION} systems online. {len(memories)} permanent memories loaded."))
        self.check_for_updates(silent=True)

    def lock_hud(self):
        if self.music_player:
            try:
                self.music_player.stop()
            except Exception:
                pass
        self.boot_stage = "SLEEP"
        self.top_bar.configure(border_color="#005f73")
        self.left_frame.configure(border_color="#005f73")
        self.right_frame.configure(border_color="#005f73")
        self.title_label.configure(text="[ CORE OFFLINE ]", text_color="#4a6fa5")
        self.state_label.configure(text="STATUS: STANDBY LOCK", text_color="#4a6fa5")
        self.entry.configure(show="", border_color="#005f73", placeholder_text="System in sleep mode. Enter wake phrase...")
        self.jarvis_say("Entering sleep mode, sir. Systems locked.")

    def handle_enter(self, event=None):
        global chat
        user_input = self.entry.get().strip()
        if not user_input:
            return
        self.entry.delete(0, "end")

        if self.boot_stage == "SLEEP":
            self.log("YOU", user_input)
            if "wake up" in user_input.lower() and ("daddy's home" in user_input.lower() or "daddys home" in user_input.lower()):
                self.boot_stage = "AUTH"
                self.state_label.configure(text="STATUS: AUTH REQUIRED", text_color="#ffd166")
                self.entry.configure(show="*", border_color="#ffd166", placeholder_text="Enter security password...")
                self.jarvis_say("Biometric wake phrase recognized. Please enter your security password, sir.")
            else:
                self.log("SYSTEM", "Access denied. Core is asleep. Enter valid wake phrase.")
            return

        if self.boot_stage == "AUTH":
            self.log("YOU", "*" * len(user_input))
            if user_input.lower() in (BOOT_PASSWORD, "mark 7", "mark seven"):
                self.unlock_hud()
            else:
                self.boot_stage = "SLEEP"
                self.state_label.configure(text="STATUS: STANDBY LOCK", text_color="#4a6fa5")
                self.entry.configure(show="", border_color="#005f73", placeholder_text="System in sleep mode. Enter wake phrase...")
                self.jarvis_say("Incorrect password. Returning to sleep mode.")
            return

        if self.boot_stage == "KEY_SETUP":
            self.log("YOU", "*" * min(len(user_input), 16))
            if len(user_input) < 20:
                self.jarvis_say("That key appears too short, sir. Please paste a valid Google AI Studio API key.")
                return
            self.configure_key(user_input)
            self.log("SYSTEM", f"API key saved locally to {CONFIG_FILE}")
            self.unlock_hud()
            return

        self.log("YOU", user_input)
        if self.bulk_mode:
            if user_input.upper() == "DONE":
                self.bulk_mode = False
                if self.bulk_count > 0:
                    save_memories(memories)
                    chat = build_chat()
                self.jarvis_say(f"Bulk upload complete. {self.bulk_count} new memories stored.")
            else:
                memories.append(user_input)
                self.bulk_count += 1
                self.log("SYSTEM", f"Queued ({self.bulk_count}): {user_input}")
            return

        cmd = user_input.lower()
        if cmd == "/exit":
            self.listening_active = False
            if self.music_player:
                try:
                    self.music_player.stop()
                except Exception:
                    pass
            self.jarvis_say("Powering down. Goodbye, sir.")
            self.after(2000, self.destroy)
        elif cmd == "/listen":
            self.toggle_listening()
        elif cmd == "/update":
            self.jarvis_say("Checking Stark servers for neural core updates...")
            self.check_for_updates(silent=False)
        elif cmd == "/stop" or cmd in ("stop music", "stop the music", "jarvis stop"):
            if self.music_player:
                try:
                    self.music_player.stop()
                    self.jarvis_say("Audio playback terminated, sir.")
                except Exception:
                    self.jarvis_say("No active audio track to stop.")
            else:
                self.jarvis_say("No active audio track to stop.")
        elif cmd.startswith("/play ") or cmd.startswith("play ") or cmd.startswith("hey play ") or cmd.startswith("jarvis play "):
            song = user_input.split("play ", 1)[1].strip()
            self.play_music(song)
        elif cmd == "/lock":
            self.lock_hud()
        elif cmd.startswith("/setkey"):
            new_key = user_input[7:].strip()
            if len(new_key) < 20:
                self.jarvis_say("Please provide a valid API key after slash setkey.")
            else:
                self.configure_key(new_key)
                self.jarvis_say("New API key saved and neural core reinitialized, sir.")
        elif cmd == "/status":
            self.jarvis_say(f"CPU usage is at {psutil.cpu_percent()} percent, and memory is at {psutil.virtual_memory().percent} percent.")
        elif cmd == "/time":
            self.jarvis_say(f"The current time is {datetime.datetime.now().strftime('%I:%M %p')}.")
        elif cmd == "/clear":
            self.chat_box.configure(state="normal")
            self.chat_box.delete("1.0", "end")
            self.chat_box.configure(state="disabled")
            chat = build_chat()
            self.jarvis_say("HUD display cleared. Permanent memories remain intact.")

        elif cmd.startswith("/scan"):
            question = user_input[5:].strip() or "Analyze what is currently on my screen and tell me what you see."
            self.state_label.configure(text="STATUS: SCANNING DISPLAY...", text_color="#00f0ff")
            threading.Thread(target=self._scan_screen, args=(question,), daemon=True).start()
        elif cmd.startswith("/feed "):
            fact = user_input[6:].strip()
            if fact:
                memories.append(fact)
                save_memories(memories)
                chat = build_chat()
                self.jarvis_say("Fact committed to permanent memory.")
            else:
                self.jarvis_say("Please provide a fact after slash feed.")
        elif cmd == "/bulk":
            self.bulk_mode, self.bulk_count = True, 0
            self.jarvis_say("Bulk upload initiated. Type one fact per message, then send DONE when finished.")
        elif cmd == "/memory":
            if not memories:
                self.jarvis_say("My permanent memory banks are currently empty, sir.")
            else:
                self.log("PERMANENT MEMORY", "\n" + "\n".join(f"{i}. {m}" for i, m in enumerate(memories, 1)))
                self.jarvis_say(f"You have {len(memories)} stored memories displayed on your HUD.")
        elif cmd.startswith("/forget"):
            arg = user_input[7:].strip().lower()
            if arg == "all":
                memories.clear()
                save_memories(memories)
                chat = build_chat()
                self.jarvis_say("All permanent memories have been wiped.")
            elif arg.isdigit() and 1 <= int(arg) <= len(memories):
                removed = memories.pop(int(arg) - 1)
                save_memories(memories)
                chat = build_chat()
                self.jarvis_say(f"Memory deleted: {removed}")
            else:
                self.jarvis_say("Specify a memory number from slash memory, or type slash forget all.")
        elif cmd.startswith("/open "):
            target = user_input[6:].strip()
            low = target.lower()
            apps = {
                "youtube": ("Opening YouTube.", "https://youtube.com"),
                "gmail": ("Opening Gmail.", "https://google.com"),
                "email": ("Opening Gmail.", "https://google.com"),
                "docs": ("Opening Google Docs.", "https://google.com"),
                "drive": ("Opening Google Drive.", "https://google.com"),
                "github": ("Opening GitHub.", "https://github.com"),
                "ai studio": ("Opening Google AI Studio.", "https://google.com"),
                "discord": ("Launching Discord.", "discord://"),
                "roblox": ("Launching Roblox.", "roblox-player:"),
                "spotify": ("Launching Spotify.", "spotify:"),
                "steam": ("Launching Steam.", "steam://open/main"),
                "notepad": ("Opening Notepad.", "notepad"),
                "calculator": ("Opening Calculator.", "calc"),
                "cmd": ("Opening Command Prompt.", "cmd"),
            }
            if low in apps:
                msg, action = apps[low]
                self.jarvis_say(msg)
                if action.startswith("http"):
                    webbrowser.open(action)
                else:
                    os.system(f"start {action}")
            else:
                self.jarvis_say(f"Searching the web for {target}.")
                webbrowser.open("https://duckduckgo.com" + urllib.parse.quote_plus(target))
        else:
            self.state_label.configure(text="STATUS: PROCESSING...", text_color="#ffd166")
            threading.Thread(target=self._ask_gemini, args=(user_input,), daemon=True).start()

    def _scan_screen(self, question):
        try:
            self.after(0, self.withdraw)
            time.sleep(0.35)
            screenshot = ImageGrab.grab()
            self.after(0, self.deiconify)
            self.after(0, self.lift)
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=[screenshot, f"You are J.A.R.V.I.S. Keep it brief (1-3 sentences) for voice readout. {question}"]
            )
            self.after(0, lambda r=response.text: self.jarvis_say(r))
        except Exception as e:
            self.after(0, self.deiconify)
            self.after(0, lambda: self.state_label.configure(text="STATUS: STANDBY", text_color="#00a8cc"))
            self.after(0, lambda err=str(e): self.log("SCAN ERROR", err))
            self.after(0, lambda: self.jarvis_say("I encountered an error scanning your display, sir."))

    def _ask_gemini(self, prompt):
        for attempt in range(3):
            try:
                response = chat.send_message(prompt)
                self.after(0, lambda r=response.text: self.jarvis_say(r))
                return
            except Exception as e:
                err = str(e)
                if ("503" in err or "high demand" in err.lower() or "overloaded" in err.lower()) and attempt < 2:
                    self.after(0, lambda a=attempt+1: self.state_label.configure(text=f"STATUS: REROUTING ({a}/2)...", text_color="#ffd166"))
                    time.sleep(2)
                    continue
                self.after(0, lambda: self.state_label.configure(text="STATUS: STANDBY", text_color="#00a8cc"))
                self.after(0, lambda err=err: self.log("GEMINI ERROR", err))
                self.after(0, lambda: self.jarvis_say("Servers are experiencing heavy traffic right now, sir. Please try again in a moment."))
                return

if __name__ == "__main__":
    app = JarvisHUD()
    app.mainloop()
