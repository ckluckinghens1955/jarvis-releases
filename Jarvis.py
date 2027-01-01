import os, json, math, time, tempfile, asyncio, threading, webbrowser, datetime, urllib.parse
import psutil, edge_tts, customtkinter as ctk
from PIL import ImageGrab
from playsound3 import playsound
from google import genai
from google.genai import types

BOOT_PASSWORD = "mark42gold"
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
        self.title("J.A.R.V.I.S. // STANDBY LOCK")
        self.geometry("950x620")
        icon_path = os.path.join(BASE_DIR, "jarvis.ico")
        if os.path.exists(icon_path):
            self.iconbitmap(icon_path)
        ctk.set_appearance_mode("dark")
        self.configure(fg_color="#050b14")
        self.boot_stage = "SLEEP"
        self.music_player = None
        self.is_speaking, self.bulk_mode, self.bulk_count, self.angle = False, False, 0, 0
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(0, weight=1)

        self.left_frame = ctk.CTkFrame(self, fg_color="#091526", border_color="#005f73", border_width=2, corner_radius=12)
        self.left_frame.grid(row=0, column=0, padx=12, pady=12, sticky="nsew")
        self.title_label = ctk.CTkLabel(self.left_frame, text="J.A.R.V.I.S. OFFLINE", font=("Consolas", 18, "bold"), text_color="#4a6fa5")
        self.title_label.pack(pady=(15, 5))
        self.canvas = ctk.CTkCanvas(self.left_frame, width=260, height=260, bg="#091526", highlightthickness=0, bd=0)
        self.canvas.pack(pady=10)
        self.state_label = ctk.CTkLabel(self.left_frame, text="STATUS: SLEEP MODE", font=("Consolas", 13, "bold"), text_color="#4a6fa5")
        self.state_label.pack(pady=5)

        self.cpu_label = ctk.CTkLabel(self.left_frame, text="CPU LOAD: 0%", font=("Consolas", 12), text_color="#7ceeff")
        self.cpu_label.pack(anchor="w", padx=25, pady=(15, 0))
        self.cpu_bar = ctk.CTkProgressBar(self.left_frame, progress_color="#00f0ff", fg_color="#0f2744")
        self.cpu_bar.pack(fill="x", padx=25, pady=5)
        self.cpu_bar.set(0)

        self.ram_label = ctk.CTkLabel(self.left_frame, text="MEMORY: 0%", font=("Consolas", 12), text_color="#7ceeff")
        self.ram_label.pack(anchor="w", padx=25, pady=(10, 0))
        self.ram_bar = ctk.CTkProgressBar(self.left_frame, progress_color="#00f0ff", fg_color="#0f2744")
        self.ram_bar.pack(fill="x", padx=25, pady=5)
        self.ram_bar.set(0)

        ctk.CTkLabel(self.left_frame, text="COMMANDS:\n/scan  /stop  /feed  /bulk\n/memory  /forget  /open\n/setkey  /clear  /status\n/time  /lock  /exit", font=("Consolas", 11), text_color="#4da6ff", justify="left").pack(side="bottom", pady=15)

        self.right_frame = ctk.CTkFrame(self, fg_color="#091526", border_color="#005f73", border_width=2, corner_radius=12)
        self.right_frame.grid(row=0, column=1, padx=(0, 12), pady=12, sticky="nsew")
        self.right_frame.grid_rowconfigure(0, weight=1)
        self.right_frame.grid_columnconfigure(0, weight=1)

        self.chat_box = ctk.CTkTextbox(self.right_frame, font=("Consolas", 13), fg_color="#050b14", text_color="#d6f9ff", border_color="#005f73", border_width=1, wrap="word", state="disabled")
        self.chat_box.grid(row=0, column=0, columnspan=2, padx=12, pady=12, sticky="nsew")

        self.entry = ctk.CTkEntry(self.right_frame, placeholder_text="System in sleep mode. Enter wake phrase...", font=("Consolas", 13), fg_color="#050b14", border_color="#005f73", text_color="#ffffff", height=40)
        self.entry.grid(row=1, column=0, padx=(12, 6), pady=(0, 12), sticky="ew")
        self.entry.bind("<Return>", self.handle_enter)
        ctk.CTkButton(self.right_frame, text="TRANSMIT", font=("Consolas", 13, "bold"), fg_color="#0077b6", hover_color="#00b4d8", width=100, height=40, command=self.handle_enter).grid(row=1, column=1, padx=(0, 12), pady=(0, 12))

        self.animate_reactor()
        self.update_telemetry()
        self.log("SYSTEM", "J.A.R.V.I.S. core is in low-power sleep mode. Enter wake phrase to initialize.")

    def log(self, sender, message):
        self.chat_box.configure(state="normal")
        self.chat_box.insert("end", f"[{sender}] {message}\n\n")
        self.chat_box.see("end")
        self.chat_box.configure(state="disabled")

    def animate_reactor(self):
        self.canvas.delete("all")
        cx, cy = 130, 130
        if self.boot_stage == "SLEEP":
            self.angle = (self.angle + 0.3) % 360
            self.canvas.create_oval(15, 15, 245, 245, outline="#1b263b", width=4)
            self.canvas.create_oval(25, 25, 235, 235, outline="#274c77", width=2)
            for i in range(10):
                self.canvas.create_arc(35, 35, 225, 225, start=self.angle + (i * 36), extent=20, style="arc", outline="#274c77", width=8)
            self.canvas.create_oval(cx - 38, cy - 38, cx + 38, cy + 38, fill="#1b263b", outline="#415a77", width=2)
        elif self.boot_stage in ("AUTH", "KEY_SETUP"):
            self.angle = (self.angle + 3) % 360
            self.canvas.create_oval(15, 15, 245, 245, outline="#664d03", width=4)
            for i in range(10):
                self.canvas.create_arc(35, 35, 225, 225, start=self.angle + (i * 36), extent=20, style="arc", outline="#ffd166", width=8)
            self.canvas.create_oval(cx - 40, cy - 40, cx + 40, cy + 40, fill="#b58300", outline="#ffe69c", width=2)
        else:
            self.angle = (self.angle + (6 if self.is_speaking else 1.5)) % 360
            self.canvas.create_oval(15, 15, 245, 245, outline="#004e64", width=4)
            self.canvas.create_oval(25, 25, 235, 235, outline="#00a8cc", width=2)
            for i in range(10):
                color = "#00f0ff" if self.is_speaking else "#0077b6"
                self.canvas.create_arc(35, 35, 225, 225, start=self.angle + (i * 36), extent=20, style="arc", outline=color, width=8)
            for i in range(6):
                self.canvas.create_arc(62, 62, 198, 198, start=-self.angle * 1.5 + (i * 60), extent=35, style="arc", outline="#48cae4", width=4)
            pulse = (math.sin(math.radians(self.angle * 4)) * 6) if self.is_speaking else 0
            self.canvas.create_oval(cx - 42 - pulse, cy - 42 - pulse, cx + 42 + pulse, cy + 42 + pulse, fill="#00b4d8", outline="#90e0ef", width=2)
            self.canvas.create_oval(cx - 26 - pulse * 0.5, cy - 26 - pulse * 0.5, cx + 26 + pulse * 0.5, cy + 26 + pulse * 0.5, fill="#e0fbfc", outline="")
        self.after(30, self.animate_reactor)

    def update_telemetry(self):
        cpu, ram = psutil.cpu_percent(interval=None), psutil.virtual_memory().percent
        self.cpu_label.configure(text=f"CPU LOAD: {cpu:.0f}%")
        self.cpu_bar.set(cpu / 100)
        self.ram_label.configure(text=f"MEMORY: {ram:.0f}%")
        self.ram_bar.set(ram / 100)
        self.after(1500, self.update_telemetry)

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
        self.title("J.A.R.V.I.S. // MARK VII INTERFACE")
        self.left_frame.configure(border_color="#00d8ff")
        self.right_frame.configure(border_color="#00d8ff")
        self.title_label.configure(text="J.A.R.V.I.S. ONLINE", text_color="#00f0ff")
        self.state_label.configure(text="STATUS: STANDBY", text_color="#00a8cc")
        self.entry.configure(show="", border_color="#00d8ff", placeholder_text="Enter command or speak to J.A.R.V.I.S...")
        if os.path.exists(WAKE_SONG_PATH):
            try:
                self.music_player = playsound(WAKE_SONG_PATH, block=False)
            except Exception as e:
                self.log("AUDIO ERROR", str(e))
        self.after(1500, lambda: self.jarvis_say(f"Welcome home, sir. Congratulations on the opening ceremonies. {len(memories)} permanent memories loaded."))

    def lock_hud(self):
        if self.music_player:
            try:
                self.music_player.stop()
            except Exception:
                pass
        self.boot_stage = "SLEEP"
        self.title("J.A.R.V.I.S. // STANDBY LOCK")
        self.left_frame.configure(border_color="#005f73")
        self.right_frame.configure(border_color="#005f73")
        self.title_label.configure(text="J.A.R.V.I.S. OFFLINE", text_color="#4a6fa5")
        self.state_label.configure(text="STATUS: SLEEP MODE", text_color="#4a6fa5")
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
            if user_input.lower() in ("wake up daddy's home", "wake up daddys home"):
                self.boot_stage = "AUTH"
                self.state_label.configure(text="STATUS: AUTH REQUIRED", text_color="#ffd166")
                self.entry.configure(show="*", border_color="#ffd166", placeholder_text="Enter security password...")
                self.jarvis_say("Biometric wake phrase recognized. Please enter your security password, sir.")
            else:
                self.log("SYSTEM", "Access denied. Core is asleep. Enter valid wake phrase.")
            return

        if self.boot_stage == "AUTH":
            self.log("YOU", "*" * len(user_input))
            if user_input == BOOT_PASSWORD:
                self.unlock_hud()
            else:
                self.boot_stage = "SLEEP"
                self.state_label.configure(text="STATUS: SLEEP MODE", text_color="#4a6fa5")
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
            if self.music_player:
                try:
                    self.music_player.stop()
                except Exception:
                    pass
            self.jarvis_say("Powering down. Goodbye, sir.")
            self.after(2000, self.destroy)
        elif cmd == "/stop":
            if self.music_player:
                try:
                    self.music_player.stop()
                    self.jarvis_say("Audio playback terminated, sir.")
                except Exception:
                    self.jarvis_say("No active audio track to stop.")
            else:
                self.jarvis_say("No active audio track to stop.")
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
                "gmail": ("Opening Gmail.", "https://mail." + "google.com"),
                "email": ("Opening Gmail.", "https://mail." + "google.com"),
                "docs": ("Opening Google Docs.", "https://docs." + "google.com"),
                "drive": ("Opening Google Drive.", "https://drive." + "google.com"),
                "github": ("Opening GitHub.", "https://github.com"),
                "ai studio": ("Opening Google AI Studio.", "https://aistudio." + "google.com"),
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
                webbrowser.open("https://duckduckgo." + "com/?q=" + urllib.parse.quote_plus(target))
        else:
            self.state_label.configure(text="STATUS: PROCESSING...", text_color="#ffd166")
            threading.Thread(target=self._ask_gemini, args=(user_input,), daemon=True).start()

    def _scan_screen(self, question):
        try:
            self.after(0, self.iconify)
            time.sleep(0.4)
            screenshot = ImageGrab.grab()
            self.after(0, self.deiconify)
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



