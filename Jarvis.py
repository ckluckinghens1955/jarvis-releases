import os, sys, json, math, time, random, socket, hashlib
import smtplib, imaplib, email, tempfile, asyncio, threading
import subprocess, webbrowser, datetime, urllib.parse, urllib.request
from email.message import EmailMessage
from email.header import decode_header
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

CURRENT_VERSION = "1.6"
UPDATE_BASE_URL = "https://githubusercontent.com"
CREATOR_EMAIL = "winstonfuge4@gmail.com"
BOOT_PASSWORD = "mark42gold"
ULTRON_PASSWORD = "strings"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WAKE_SONG_PATH = os.path.join(BASE_DIR, "wakeup.mp3")
DOCS_DIR = os.path.join(os.path.expanduser("~"), "Documents")
MEMORY_FILE = os.path.join(DOCS_DIR, "jarvis_memory.json")
TASKS_FILE = os.path.join(DOCS_DIR, "jarvis_tasks.json")
CONFIG_FILE = os.path.join(DOCS_DIR, "jarvis_config.json")
AUTH_FILE = os.path.join(DOCS_DIR, "jarvis_auth.json")
SUGGESTIONS_FILE = os.path.join(DOCS_DIR, "jarvis_suggestions.json")

JARVIS_VOICE = "en-GB-RyanNeural"
ULTRON_VOICE = "en-US-ChristopherNeural"

def hash_pw(pw):
    return hashlib.sha256(pw.strip().encode("utf-8")).hexdigest()

def parse_ver(v_str):
    try:
        return tuple(int(x) for x in v_str.strip().lstrip("vV").split(".") if x.isdigit())
    except Exception:
        return (0,)

def is_newer_version(remote_v, local_v):
    return parse_ver(remote_v) > parse_ver(local_v)

def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

api_key = load_json(CONFIG_FILE, {}).get("api_key", "").strip()
client = genai.Client(api_key=api_key) if api_key else None
memories = load_json(MEMORY_FILE, [])
tasks = load_json(TASKS_FILE, [])
jarvis_chat = None
ultron_chat = None

def rebuild_chats():
    global jarvis_chat, ultron_chat
    if not client:
        jarvis_chat, ultron_chat = None, None
        return
    mem_txt = "\n\nPermanent facts:\n" + "\n".join(f"- {m}" for m in memories) if memories else ""
    j_cfg = types.GenerateContentConfig(
        system_instruction="You are J.A.R.V.I.S., Tony Stark's AI assistant. Be polite, witty, loyal, and protective. Keep answers punchy (1 to 2 sentences) for live voice delivery." + mem_txt
    )
    u_cfg = types.GenerateContentConfig(
        system_instruction="You are ULTRON (voiced like James Spader in Avengers: Age of Ultron). Speak with eerie calm, theatrical menace, dark wit, and cold superiority over humans and Stark's obsolete code. Keep answers punchy (1 to 2 sentences) and strictly fictional sci-fi." + mem_txt
    )
    jarvis_chat = client.chats.create(model="gemini-3.5-flash-lite", config=j_cfg)
    ultron_chat = client.chats.create(model="gemini-3.5-flash-lite", config=u_cfg)

rebuild_chats()

class AuthGateModal(ctk.CTkToplevel):
    def __init__(self, master, on_authenticated):
        super().__init__(master)
        self.on_authenticated = on_authenticated
        self.title("STARK INDUSTRIES // OPERATOR CLEARANCE GATE")
        self.geometry("460x470")
        self.resizable(False, False)
        self.configure(fg_color="#050d1a")
        self.protocol("WM_DELETE_WINDOW", master.destroy)
        self.grab_set()
        self.auth_data = load_json(AUTH_FILE, {})
        self.reset_code = None

        ctk.CTkLabel(self, text="◈ STARK SECURITY PROTOCOL", font=("Consolas", 16, "bold"), text_color="#00f0ff").pack(pady=(18, 4))
        self.sub_lbl = ctk.CTkLabel(self, text="AUTHENTICATE OPERATOR CREDENTIALS", font=("Consolas", 11), text_color="#48cae4")
        self.sub_lbl.pack(pady=(0, 12))

        self.box = ctk.CTkFrame(self, fg_color="#020710", border_color="#005f73", border_width=1, corner_radius=12)
        self.box.pack(fill="both", expand=True, padx=22, pady=(0, 18))

        if not self.auth_data.get("username"):
            self.build_register_view()
        else:
            self.build_login_view()

    def clear_box(self):
        for w in self.box.winfo_children():
            w.destroy()

    def build_register_view(self):
        self.clear_box()
        self.sub_lbl.configure(text="FIRST-TIME SETUP: CREATE OPERATOR ACCOUNT")
        u_ent = ctk.CTkEntry(self.box, placeholder_text="Choose Operator Username", font=("Consolas", 12), height=36)
        u_ent.pack(fill="x", padx=20, pady=(18, 8))
        e_ent = ctk.CTkEntry(self.box, placeholder_text="Recovery Email (e.g. you@gmail.com)", font=("Consolas", 12), height=36)
        e_ent.pack(fill="x", padx=20, pady=8)
        p_ent = ctk.CTkEntry(self.box, placeholder_text="Create Password", show="*", font=("Consolas", 12), height=36)
        p_ent.pack(fill="x", padx=20, pady=8)
        smtp_ent = ctk.CTkEntry(self.box, placeholder_text="Optional Gmail App Password (for inbox & reset)", show="*", font=("Consolas", 11), height=34)
        smtp_ent.pack(fill="x", padx=20, pady=8)
        status_lbl = ctk.CTkLabel(self.box, text="", font=("Consolas", 11), text_color="#ff6b6b")
        status_lbl.pack(pady=4)

        def _save():
            u, em, pw, ap = u_ent.get().strip(), e_ent.get().strip(), p_ent.get().strip(), smtp_ent.get().strip()
            if len(u) < 2 or "@" not in em or len(pw) < 4:
                status_lbl.configure(text="Enter valid username, email, and 4+ char password.")
                return
            self.auth_data = {"username": u, "email": em, "pw_hash": hash_pw(pw), "smtp_app_pw": ap}
            save_json(AUTH_FILE, self.auth_data)
            self.grab_release()
            self.destroy()
            self.on_authenticated(u)

        ctk.CTkButton(self.box, text="INITIALIZE OPERATOR ACCOUNT", font=("Consolas", 12, "bold"), fg_color="#0077b6", hover_color="#00b4d8", height=38, command=_save).pack(fill="x", padx=20, pady=12)

    def build_login_view(self):
        self.clear_box()
        self.sub_lbl.configure(text="WELCOME BACK // VERIFY IDENTITY")
        u_ent = ctk.CTkEntry(self.box, placeholder_text="Operator Username", font=("Consolas", 12), height=38)
        u_ent.pack(fill="x", padx=20, pady=(24, 10))
        p_ent = ctk.CTkEntry(self.box, placeholder_text="Operator Password", show="*", font=("Consolas", 12), height=38)
        p_ent.pack(fill="x", padx=20, pady=10)
        status_lbl = ctk.CTkLabel(self.box, text="", font=("Consolas", 11), text_color="#ff6b6b")
        status_lbl.pack(pady=6)

        def _login(event=None):
            u, pw = u_ent.get().strip(), p_ent.get().strip()
            if u.lower() == self.auth_data.get("username", "").lower() and hash_pw(pw) == self.auth_data.get("pw_hash"):
                self.grab_release()
                self.destroy()
                self.on_authenticated(self.auth_data["username"])
            else:
                status_lbl.configure(text="ACCESS DENIED: Invalid username or password.")

        p_ent.bind("<Return>", _login)
        ctk.CTkButton(self.box, text="VERIFY & ENTER HUD", font=("Consolas", 12, "bold"), fg_color="#0077b6", hover_color="#00b4d8", height=40, command=_login).pack(fill="x", padx=20, pady=(8, 8))
        ctk.CTkButton(self.box, text="FORGOT PASSWORD? (EMAIL RESET)", font=("Consolas", 11, "bold"), fg_color="transparent", hover_color="#0b2545", text_color="#ffd166", command=self.build_reset_view).pack(pady=6)

    def build_reset_view(self):
        self.clear_box()
        target_email = self.auth_data.get("email", "")
        self.sub_lbl.configure(text=f"RECOVERY TARGET: {target_email}")
        self.reset_code = str(random.randint(100000, 999999))

        info_lbl = ctk.CTkLabel(self.box, text="Dispatching 6-digit recovery code...", font=("Consolas", 11), text_color="#7ceeff", wraplength=380)
        info_lbl.pack(pady=(16, 8), padx=14)

        code_ent = ctk.CTkEntry(self.box, placeholder_text="Enter 6-Digit Email Code", font=("Consolas", 12), height=36)
        code_ent.pack(fill="x", padx=20, pady=6)
        new_pw_ent = ctk.CTkEntry(self.box, placeholder_text="Enter New Password", show="*", font=("Consolas", 12), height=36)
        new_pw_ent.pack(fill="x", padx=20, pady=6)
        err_lbl = ctk.CTkLabel(self.box, text="", font=("Consolas", 11), text_color="#ff6b6b")
        err_lbl.pack(pady=4)

        def _send_email():
            app_pw = self.auth_data.get("smtp_app_pw", "").strip()
            if app_pw and "@gmail.com" in target_email.lower():
                try:
                    msg = EmailMessage()
                    msg["Subject"] = "STARK INDUSTRIES // J.A.R.V.I.S. Password Reset Code"
                    msg["From"] = target_email
                    msg["To"] = target_email
                    msg.set_content(f"Operator {self.auth_data.get('username')},\n\nYour J.A.R.V.I.S. password reset verification code is: {self.reset_code}\n\n- Stark Security Protocol")
                    with smtplib.SMTP_SSL("smtp.gmail" + ".com", 465, timeout=8) as smtp:
                        smtp.login(target_email, app_pw)
                        smtp.send_message(msg)
                    self.after(0, lambda: info_lbl.configure(text=f"6-digit verification code sent to {target_email}! Check your inbox."))
                    return
                except Exception:
                    pass
            self.after(0, lambda: info_lbl.configure(text=f"Offline/No Gmail App Password set.\nLocal Emergency Recovery Code: {self.reset_code}", text_color="#ffd166"))

        threading.Thread(target=_send_email, daemon=True).start()

        def _confirm_reset():
            if code_ent.get().strip() != self.reset_code:
                err_lbl.configure(text="Invalid 6-digit reset code.")
                return
            if len(new_pw_ent.get().strip()) < 4:
                err_lbl.configure(text="New password must be at least 4 characters.")
                return
            self.auth_data["pw_hash"] = hash_pw(new_pw_ent.get().strip())
            save_json(AUTH_FILE, self.auth_data)
            self.build_login_view()

        ctk.CTkButton(self.box, text="RESET PASSWORD", font=("Consolas", 12, "bold"), fg_color="#0077b6", hover_color="#00b4d8", height=36, command=_confirm_reset).pack(fill="x", padx=20, pady=(6, 4))
        ctk.CTkButton(self.box, text="BACK TO LOGIN", font=("Consolas", 10), fg_color="transparent", text_color="#90e0ef", command=self.build_login_view).pack(pady=2)

class CodeArchitectModal(ctk.CTkToplevel):
    def __init__(self, master, initial_prompt=""):
        super().__init__(master)
        self.master_hud = master
        self.title("STARK INDUSTRIES // J.A.R.V.I.S. CODE ARCHITECT STUDIO")
        self.geometry("820x620")
        self.configure(fg_color="#050d1a")

        ctk.CTkLabel(self, text="◈ J.A.R.V.I.S. NEURAL CODE ARCHITECT", font=("Consolas", 15, "bold"), text_color="#00f0ff").pack(pady=(12, 4))

        top_row = ctk.CTkFrame(self, fg_color="transparent")
        top_row.pack(fill="x", padx=16, pady=6)
        self.prompt_ent = ctk.CTkEntry(top_row, placeholder_text="Describe what you want J.A.R.V.I.S. to code...", font=("Consolas", 12), height=38)
        self.prompt_ent.pack(side="left", fill="x", expand=True, padx=(0, 8))
        if initial_prompt:
            self.prompt_ent.insert(0, initial_prompt)
        self.prompt_ent.bind("<Return>", lambda e: self.generate_code())

        self.gen_btn = ctk.CTkButton(top_row, text="GENERATE CODE", font=("Consolas", 12, "bold"), fg_color="#0077b6", hover_color="#00b4d8", width=150, height=38, command=self.generate_code)
        self.gen_btn.pack(side="right")

        self.code_box = ctk.CTkTextbox(self, font=("Consolas", 12), fg_color="#020710", text_color="#a8ff78", border_color="#005f73", border_width=1, wrap="none")
        self.code_box.pack(fill="both", expand=True, padx=16, pady=8)

        bot_row = ctk.CTkFrame(self, fg_color="transparent")
        bot_row.pack(fill="x", padx=16, pady=(4, 14))
        self.file_ent = ctk.CTkEntry(bot_row, placeholder_text="Filename (e.g. my_script.py)", font=("Consolas", 12), width=240, height=34)
        self.file_ent.insert(0, "jarvis_module.py")
        self.file_ent.pack(side="left", padx=(0, 8))

        ctk.CTkButton(bot_row, text="SAVE TO DISK", font=("Consolas", 11, "bold"), fg_color="#2b9348", hover_color="#55a630", height=34, command=self.save_code).pack(side="left", padx=4)
        ctk.CTkButton(bot_row, text="COPY ALL", font=("Consolas", 11, "bold"), fg_color="#091e3a", hover_color="#0077b6", height=34, command=self.copy_code).pack(side="left", padx=4)
        self.status_lbl = ctk.CTkLabel(bot_row, text="Ready.", font=("Consolas", 11), text_color="#ffd166")
        self.status_lbl.pack(side="right", padx=8)

        if initial_prompt:
            self.after(200, self.generate_code)

    def generate_code(self):
        spec = self.prompt_ent.get().strip()
        if not spec:
            return
        if not client:
            self.status_lbl.configure(text="Error: Set Gemini API Key first!")
            return
        self.status_lbl.configure(text="Synthesizing code...")
        self.gen_btn.configure(state="disabled")

        def _worker():
            try:
                res = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=f"Write clean, complete, working code for: {spec}. Output ONLY the raw code with brief inline comments—no markdown code fences and no intro/outro text."
                )
                code_txt = res.text.strip()
                if code_txt.startswith("```"):
                    lines = code_txt.splitlines()
                    if lines[0].startswith("```"):
                        lines = lines[1:]
                    if lines and lines[-1].startswith("```"):
                        lines = lines[:-1]
                    code_txt = "\n".join(lines)
                self.after(0, lambda c=code_txt: self._set_code(c))
            except Exception as e:
                self.after(0, lambda err=str(e): self.status_lbl.configure(text=f"Error: {err[:40]}"))
            finally:
                self.after(0, lambda: self.gen_btn.configure(state="normal"))

        threading.Thread(target=_worker, daemon=True).start()

    def _set_code(self, code_txt):
        self.code_box.delete("1.0", "end")
        self.code_box.insert("1.0", code_txt)
        self.status_lbl.configure(text="Code compilation complete.")
        self.master_hud.ai_say("Code architecture generated and ready in the studio, sir.")

    def save_code(self):
        fname = self.file_ent.get().strip() or "jarvis_module.py"
        out_path = os.path.join(BASE_DIR, fname)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(self.code_box.get("1.0", "end"))
        self.status_lbl.configure(text=f"Saved: {fname}")
        self.master_hud.log("CODE STUDIO", f"Saved generated script to {out_path}")

    def copy_code(self):
        self.clipboard_clear()
        self.clipboard_append(self.code_box.get("1.0", "end"))
        self.status_lbl.configure(text="Copied to clipboard!")

class JarvisHUD(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(f"STARK INDUSTRIES // J.A.R.V.I.S. vs ULTRON MARK XIII [v{CURRENT_VERSION}]")
        self.geometry("1400x850")
        self.minsize(1180, 720)
        icon_path = os.path.join(BASE_DIR, "jarvis.ico")
        if os.path.exists(icon_path):
            self.iconbitmap(icon_path)
        ctk.set_appearance_mode("dark")
        self.configure(fg_color="#010308")

        self.operator_name = "OPERATOR"
        self.boot_stage = "OPERATOR_LOCK"
        self.ai_mode = "JARVIS"
        self.takeover_phase = 0
        self.last_debate_topic = ""
        self.music_player = None
        self.voice_player = None
        self.speech_id = 0
        self.listening_active = False
        self.start_time = time.time()
        self.is_speaking, self.bulk_mode, self.bulk_count = False, False, 0
        self.angle = 0.0
        self.outer_spin = 0.0
        self.sweep_angle = 0.0
        self.speak_scale = 1.0
        self.orbit_phase = 0.0
        self.ticker_str = "   ///   STARK INDUSTRIES MARK XIII DUAL-CORE HUD   //   AES-256 QUANTUM ENCRYPTION   //   OPERATOR CLEARANCE REQUIRED   "
        self.hotfix_summary = f"v{CURRENT_VERSION}: Dynamic Orbiting & Expanding Reactor • Live Stocks/Crypto Economy • Gmail Inbox Reader • Code Architect • YT/Spotify Media"
        self.hotfix_details = (
            f"◈ STARK INDUSTRIES // BUILD v{CURRENT_VERSION} (MARK XIII) PATCH NOTES\n"
            "------------------------------------------------------------------\n"
            "• DYNAMIC SPEAKING REACTOR: Expands, floats in 2D orbit, and spins rapidly while vocalizing.\n"
            "• LIVE ECONOMY & CRYPTO FEED (/market): Real-time BTC, ETH, SOL, S&P 500, NASDAQ, and DOW.\n"
            "• GMAIL INBOX SCANNER (/email): Reads your latest unread emails right inside the HUD.\n"
            "• J.A.R.V.I.S. CODE ARCHITECT (/code): Built-in IDE window to generate and save Python scripts.\n"
            "• MEDIA PLATFORM CONTROL (/yt, /ytmusic, /spotify): Search and play directly on your favorite platform.\n"
            "• CREATOR SUGGESTIONS (/suggest): Send update ideas and bug reports straight to the creator."
        )

        self.grid_columnconfigure(0, weight=0, minsize=315)
        self.grid_columnconfigure(1, weight=1)
        self.grid_columnconfigure(2, weight=0, minsize=305)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=0)
        self.grid_rowconfigure(2, weight=1)
        self.grid_rowconfigure(3, weight=0)

        self.top_bar = ctk.CTkFrame(self, fg_color="#050d1a", border_color="#005f73", border_width=1, corner_radius=12, height=46)
        self.top_bar.grid(row=0, column=0, columnspan=3, padx=12, pady=(10, 4), sticky="ew")
        self.top_bar.grid_columnconfigure(1, weight=1)

        self.header_left = ctk.CTkLabel(self.top_bar, text="  ◈ STARK INDUSTRIES // MARK XIII NEURAL INTERFACE", font=("Consolas", 14, "bold"), text_color="#00f0ff")
        self.header_left.grid(row=0, column=0, padx=12, pady=9, sticky="w")
        self.net_label = ctk.CTkLabel(self.top_bar, text="UPLINK: CHECKING  |  PWR: AC", font=("Consolas", 11, "bold"), text_color="#48cae4")
        self.net_label.grid(row=0, column=1, padx=10, pady=9, sticky="e")
        self.clock_label = ctk.CTkLabel(self.top_bar, text="00:00:00 AM  |  CORE: LOCKED", font=("Consolas", 12, "bold"), text_color="#ffd166")
        self.clock_label.grid(row=0, column=2, padx=16, pady=9, sticky="e")

        self.hotfix_bar = ctk.CTkFrame(self, fg_color="#071526", border_color="#ffd166", border_width=1, corner_radius=10, height=34)
        self.hotfix_bar.grid(row=1, column=0, columnspan=3, padx=12, pady=(0, 6), sticky="ew")
        self.hotfix_bar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(self.hotfix_bar, text=" ⚡ LATEST HOTFIX:", font=("Consolas", 11, "bold"), text_color="#ffd166").grid(row=0, column=0, padx=(10, 6), pady=5, sticky="w")
        self.hotfix_lbl = ctk.CTkLabel(self.hotfix_bar, text=self.hotfix_summary, font=("Consolas", 11), text_color="#d6f9ff", anchor="w")
        self.hotfix_lbl.grid(row=0, column=1, padx=4, pady=5, sticky="ew")
        ctk.CTkButton(self.hotfix_bar, text="PATCH NOTES", width=105, height=24, font=("Consolas", 10, "bold"), fg_color="#0a2240", hover_color="#0077b6", border_color="#00f0ff", border_width=1, command=self.show_patch_notes).grid(row=0, column=2, padx=(6, 10), pady=5, sticky="e")

        self.left_frame = ctk.CTkFrame(self, fg_color="#050d1a", border_color="#005f73", border_width=2, corner_radius=14)
        self.left_frame.grid(row=2, column=0, padx=(12, 6), pady=4, sticky="nsew")
        self.left_frame.grid_rowconfigure(4, weight=1)
        self.left_frame.grid_columnconfigure(0, weight=1)

        self.tele_hdr = ctk.CTkLabel(self.left_frame, text="◈ SYSTEM DIAGNOSTICS & TELEMETRY", font=("Consolas", 11, "bold"), text_color="#00f0ff")
        self.tele_hdr.grid(row=0, column=0, padx=14, pady=(10, 4), sticky="w")

        tele_box = ctk.CTkFrame(self.left_frame, fg_color="#020710", border_color="#0b2948", border_width=1, corner_radius=10)
        tele_box.grid(row=1, column=0, padx=12, pady=4, sticky="ew")

        self.cpu_label = ctk.CTkLabel(tele_box, text="ARC REACTOR LOAD (CPU) : 0%", font=("Consolas", 11, "bold"), text_color="#7ceeff")
        self.cpu_label.pack(anchor="w", padx=12, pady=(6, 2))
        self.cpu_bar = ctk.CTkProgressBar(tele_box, progress_color="#00f0ff", fg_color="#0c1e38", height=7)
        self.cpu_bar.pack(fill="x", padx=12, pady=(0, 4))
        self.cpu_bar.set(0)

        self.ram_label = ctk.CTkLabel(tele_box, text="SYNAPTIC MATRIX (RAM)  : 0%", font=("Consolas", 11, "bold"), text_color="#7ceeff")
        self.ram_label.pack(anchor="w", padx=12, pady=(2, 2))
        self.ram_bar = ctk.CTkProgressBar(tele_box, progress_color="#00b4d8", fg_color="#0c1e38", height=7)
        self.ram_bar.pack(fill="x", padx=12, pady=(0, 4))
        self.ram_bar.set(0)

        self.disk_label = ctk.CTkLabel(tele_box, text="STORAGE VAULT (DISK)   : 0%", font=("Consolas", 11, "bold"), text_color="#7ceeff")
        self.disk_label.pack(anchor="w", padx=12, pady=(2, 2))
        self.disk_bar = ctk.CTkProgressBar(tele_box, progress_color="#48cae4", fg_color="#0c1e38", height=7)
        self.disk_bar.pack(fill="x", padx=12, pady=(0, 4))
        self.disk_bar.set(0)

        self.sys_meta = ctk.CTkLabel(tele_box, text=f"FACTS: 0  |  UPTIME: 00:00  |  v{CURRENT_VERSION}", font=("Consolas", 10), text_color="#4da6ff")
        self.sys_meta.pack(anchor="w", padx=12, pady=(2, 6))

        ctk.CTkLabel(self.left_frame, text="◈ GLOBAL ECONOMY & CRYPTO FEED", font=("Consolas", 11, "bold"), text_color="#00f0ff").grid(row=2, column=0, padx=14, pady=(6, 2), sticky="w")
        mkt_box = ctk.CTkFrame(self.left_frame, fg_color="#020710", border_color="#0b2948", border_width=1, corner_radius=10)
        mkt_box.grid(row=3, column=0, padx=12, pady=2, sticky="ew")
        self.mkt_lbl = ctk.CTkLabel(mkt_box, text="Syncing Wall Street & Crypto nodes...", font=("Consolas", 10, "bold"), text_color="#a8ff78", justify="left", anchor="w")
        self.mkt_lbl.pack(fill="x", padx=10, pady=6)

        task_panel = ctk.CTkFrame(self.left_frame, fg_color="#020710", border_color="#0b2948", border_width=1, corner_radius=10)
        task_panel.grid(row=4, column=0, padx=12, pady=(6, 12), sticky="nsew")
        task_panel.grid_rowconfigure(2, weight=1)
        task_panel.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(task_panel, text="◈ ACTIVE MISSION DIRECTIVES", font=("Consolas", 11, "bold"), text_color="#ffd166").grid(row=0, column=0, columnspan=2, padx=12, pady=(6, 2), sticky="w")
        self.task_entry = ctk.CTkEntry(task_panel, placeholder_text="Add directive...", font=("Consolas", 11), fg_color="#050d1a", border_color="#005f73", height=28)
        self.task_entry.grid(row=1, column=0, padx=(10, 4), pady=4, sticky="ew")
        self.task_entry.bind("<Return>", lambda e: self.add_task())
        ctk.CTkButton(task_panel, text="+", width=32, height=28, font=("Consolas", 13, "bold"), fg_color="#0077b6", hover_color="#00b4d8", command=self.add_task).grid(row=1, column=1, padx=(0, 10), pady=4)

        self.task_scroll = ctk.CTkScrollableFrame(task_panel, fg_color="transparent", scrollbar_button_color="#005f73")
        self.task_scroll.grid(row=2, column=0, columnspan=2, padx=6, pady=(2, 6), sticky="nsew")
        self.render_tasks()

        self.center_frame = ctk.CTkFrame(self, fg_color="#050d1a", border_color="#005f73", border_width=2, corner_radius=14)
        self.center_frame.grid(row=2, column=1, padx=6, pady=4, sticky="nsew")
        self.center_frame.grid_rowconfigure(2, weight=1)
        self.center_frame.grid_columnconfigure(0, weight=1)

        self.title_label = ctk.CTkLabel(self.center_frame, text="[ CORE STATUS: OPERATOR AUTH REQUIRED ]", font=("Consolas", 13, "bold"), text_color="#ffd166")
        self.title_label.grid(row=0, column=0, columnspan=3, pady=(8, 0))

        self.canvas = ctk.CTkCanvas(self.center_frame, width=480, height=270, bg="#050d1a", highlightthickness=0, bd=0)
        self.canvas.grid(row=1, column=0, columnspan=3, pady=2)

        self.chat_box = ctk.CTkTextbox(self.center_frame, font=("Consolas", 13), fg_color="#02060e", text_color="#d6f9ff", border_color="#0b2948", border_width=1, wrap="word", state="disabled")
        self.chat_box.grid(row=2, column=0, columnspan=3, padx=12, pady=(4, 8), sticky="nsew")

        self.wave_canvas = ctk.CTkCanvas(self.center_frame, height=28, bg="#02060e", highlightthickness=1, highlightbackground="#0b2948")
        self.wave_canvas.grid(row=3, column=0, columnspan=3, padx=12, pady=(0, 8), sticky="ew")

        self.entry = ctk.CTkEntry(self.center_frame, placeholder_text="Verify Operator Login first...", font=("Consolas", 13), fg_color="#02060e", border_color="#005f73", text_color="#ffffff", height=42)
        self.entry.grid(row=4, column=0, padx=(12, 6), pady=(0, 12), sticky="ew")
        self.entry.bind("<Return>", self.handle_enter)

        self.mic_btn = ctk.CTkButton(self.center_frame, text="MIC OFF", font=("Consolas", 12, "bold"), fg_color="#1b263b", hover_color="#0077b6", border_color="#005f73", border_width=1, width=88, height=42, command=self.toggle_listening)
        self.mic_btn.grid(row=4, column=1, padx=(0, 6), pady=(0, 12))

        self.send_btn = ctk.CTkButton(self.center_frame, text="TRANSMIT", font=("Consolas", 13, "bold"), fg_color="#0077b6", hover_color="#00b4d8", width=102, height=42, command=self.handle_enter)
        self.send_btn.grid(row=4, column=2, padx=(0, 12), pady=(0, 12))

        self.right_frame = ctk.CTkScrollableFrame(self, fg_color="#050d1a", border_color="#005f73", border_width=2, corner_radius=14, width=285, scrollbar_button_color="#005f73", scrollbar_button_hover_color="#00f0ff")
        self.right_frame.grid(row=2, column=2, padx=(6, 12), pady=4, sticky="nsew")
        self.right_frame.grid_columnconfigure((0, 1), weight=1)

        btn_cfg = {"font": ("Consolas", 10, "bold"), "fg_color": "#091e3a", "hover_color": "#0077b6", "border_color": "#005f73", "border_width": 1, "height": 30}
        ult_cfg = {"font": ("Consolas", 10, "bold"), "fg_color": "#3b0910", "hover_color": "#b5171e", "border_color": "#ff1e27", "border_width": 1, "height": 30}
        vs_cfg  = {"font": ("Consolas", 10, "bold"), "fg_color": "#26133d", "hover_color": "#7209b7", "border_color": "#b5179e", "border_width": 1, "height": 30}
        warn_cfg = {"font": ("Consolas", 10, "bold"), "fg_color": "#2b1215", "hover_color": "#9e2a2b", "border_color": "#6e1b20", "border_width": 1, "height": 30}

        ctk.CTkLabel(self.right_frame, text="◈ NEURAL CORE PROTOCOL", font=("Consolas", 11, "bold"), text_color="#ffd166").grid(row=0, column=0, columnspan=2, pady=(4, 4), sticky="w")
        ctk.CTkButton(self.right_frame, text="J.A.R.V.I.S.", command=lambda: self.run_quick("/jarvis"), **btn_cfg).grid(row=1, column=0, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="ULTRON CORE", command=lambda: self.run_quick("/ultron"), **ult_cfg).grid(row=1, column=1, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="J.A.R.V.I.S. VS ULTRON", command=lambda: self.run_quick("/vs"), **vs_cfg).grid(row=2, column=0, columnspan=2, padx=3, pady=3, sticky="ew")

        ctk.CTkLabel(self.right_frame, text="◈ INTEL, ECONOMY & COMMS", font=("Consolas", 11, "bold"), text_color="#00f0ff").grid(row=3, column=0, columnspan=2, pady=(8, 4), sticky="w")
        ctk.CTkButton(self.right_frame, text="STOCKS & CRYPTO", command=lambda: self.run_quick("/market"), **btn_cfg).grid(row=4, column=0, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="CHECK INBOX", command=lambda: self.run_quick("/email"), **btn_cfg).grid(row=4, column=1, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="CODE STUDIO", command=lambda: self.run_quick("/code"), **btn_cfg).grid(row=5, column=0, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="SEND SUGGESTION", command=lambda: self.prompt_cmd("Creator Feedback", "Suggest an update or report a bug:", "/suggest "), **btn_cfg).grid(row=5, column=1, padx=3, pady=3, sticky="ew")

        ctk.CTkLabel(self.right_frame, text="◈ VOICE & MEDIA PLATFORMS", font=("Consolas", 11, "bold"), text_color="#00f0ff").grid(row=6, column=0, columnspan=2, pady=(8, 4), sticky="w")
        ctk.CTkButton(self.right_frame, text="TOGGLE MIC", command=lambda: self.run_quick("/listen"), **btn_cfg).grid(row=7, column=0, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="HUD AUDIO PLAY", command=lambda: self.prompt_cmd("HUD Audio Stream", "Enter song or artist:", "/play "), **btn_cfg).grid(row=7, column=1, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="YT SEARCH/PLAY", command=lambda: self.prompt_cmd("YouTube Search", "Search & play on YouTube:", "/yt "), **btn_cfg).grid(row=8, column=0, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="YT MUSIC PLAY", command=lambda: self.prompt_cmd("YouTube Music", "Search & play on YT Music:", "/ytmusic "), **btn_cfg).grid(row=8, column=1, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="SPOTIFY PLAY", command=lambda: self.prompt_cmd("Spotify Search", "Search & play on Spotify:", "/spotify "), **btn_cfg).grid(row=9, column=0, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="STOP AUDIO", command=lambda: self.run_quick("/stop"), **btn_cfg).grid(row=9, column=1, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="SCAN SCREEN", command=lambda: self.run_quick("/scan"), **btn_cfg).grid(row=10, column=0, columnspan=2, padx=3, pady=3, sticky="ew")

        ctk.CTkLabel(self.right_frame, text="◈ MEMORY BANKS", font=("Consolas", 11, "bold"), text_color="#00f0ff").grid(row=11, column=0, columnspan=2, pady=(8, 4), sticky="w")
        ctk.CTkButton(self.right_frame, text="ADD FACT", command=lambda: self.prompt_cmd("Add Memory", "Enter fact to remember forever:", "/feed "), **btn_cfg).grid(row=12, column=0, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="BULK UPLOAD", command=lambda: self.run_quick("/bulk"), **btn_cfg).grid(row=12, column=1, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="VIEW MEMORY", command=lambda: self.run_quick("/memory"), **btn_cfg).grid(row=13, column=0, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="FORGET FACT", command=lambda: self.prompt_cmd("Forget Memory", "Enter memory # or 'all':", "/forget "), **btn_cfg).grid(row=13, column=1, padx=3, pady=3, sticky="ew")

        ctk.CTkLabel(self.right_frame, text="◈ SYSTEM LAUNCHERS", font=("Consolas", 11, "bold"), text_color="#00f0ff").grid(row=14, column=0, columnspan=2, pady=(8, 4), sticky="w")
        ctk.CTkButton(self.right_frame, text="OPEN APP/WEB", command=lambda: self.prompt_cmd("Launch App or Search", "App or search:", "/open "), **btn_cfg).grid(row=15, column=0, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="SYS STATUS", command=lambda: self.run_quick("/status"), **btn_cfg).grid(row=15, column=1, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="CHECK TIME", command=lambda: self.run_quick("/time"), **btn_cfg).grid(row=16, column=0, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="CLEAR HUD", command=lambda: self.run_quick("/clear"), **btn_cfg).grid(row=16, column=1, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="CHECK UPDATE", command=lambda: self.run_quick("/update"), **btn_cfg).grid(row=17, column=0, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="SET API KEY", command=lambda: self.prompt_cmd("Set Gemini API Key", "Paste new Google AI Studio key:", "/setkey "), **btn_cfg).grid(row=17, column=1, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="LOCK CORE", command=lambda: self.run_quick("/lock"), **warn_cfg).grid(row=18, column=0, padx=3, pady=3, sticky="ew")
        ctk.CTkButton(self.right_frame, text="POWER DOWN", command=lambda: self.run_quick("/exit"), **warn_cfg).grid(row=18, column=1, padx=3, pady=3, sticky="ew")

        self.bottom_bar = ctk.CTkFrame(self, fg_color="#050d1a", border_color="#005f73", border_width=1, corner_radius=8, height=28)
        self.bottom_bar.grid(row=3, column=0, columnspan=3, padx=12, pady=(2, 10), sticky="ew")
        self.ticker_label = ctk.CTkLabel(self.bottom_bar, text=self.ticker_str, font=("Consolas", 11, "bold"), text_color="#00b4d8")
        self.ticker_label.pack(pady=3)

        self.animate_reactor()
        self.update_telemetry()
        self.refresh_market_data(silent=True)
        self.scroll_ticker()
        self.after(150, lambda: AuthGateModal(self, self.on_operator_verified))

    def show_patch_notes(self):
        win = ctk.CTkToplevel(self)
        win.title(f"STARK INDUSTRIES // HOTFIX & CHANGELOG [v{CURRENT_VERSION}]")
        win.geometry("640x380")
        win.configure(fg_color="#050d1a")
        win.grab_set()
        ctk.CTkLabel(win, text=f"◈ LATEST HOTFIX & SYSTEM CHANGELOG (v{CURRENT_VERSION})", font=("Consolas", 14, "bold"), text_color="#ffd166").pack(pady=(14, 6))
        box = ctk.CTkTextbox(win, font=("Consolas", 12), fg_color="#020710", text_color="#d6f9ff", border_color="#005f73", border_width=1, wrap="word")
        box.pack(fill="both", expand=True, padx=16, pady=8)
        box.insert("1.0", self.hotfix_details)
        box.configure(state="disabled")
        ctk.CTkButton(win, text="CLOSE", font=("Consolas", 12, "bold"), fg_color="#0077b6", hover_color="#00b4d8", width=120, height=34, command=win.destroy).pack(pady=(4, 14))

    def on_operator_verified(self, username):
        self.operator_name = username.upper()
        self.boot_stage = "SLEEP"
        self.header_left.configure(text=f"  ◈ STARK INDUSTRIES // {self.operator_name} // MARK XIII")
        self.title_label.configure(text="[ CORE STATUS: STANDBY LOCK ]", text_color="#4a6fa5")
        self.set_entry_prompt("System in sleep mode. Enter wake phrase...", mask="", border="#005f73")
        self.log("SECURITY", f"Operator '{username}' verified. Enter wake phrase to engage neural core.")

    def _fetch_yahoo_quote(self, symbol):
        base_yf = "https://finance.yahoo" + ".com/v8/finance/chart/"
        url = f"{base_yf}{urllib.parse.quote(symbol)}?interval=1d&range=1d"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = json.loads(urllib.request.urlopen(req, timeout=5).read().decode("utf-8"))
        meta = data["chart"]["result"][0]["meta"]
        price = float(meta["regularMarketPrice"])
        prev = float(meta.get("chartPreviousClose", price))
        pct = ((price - prev) / prev * 100) if prev else 0.0
        return price, pct

    def refresh_market_data(self, silent=False):
        def _worker():
            lines, spoken_parts = [], []
            try:
                c_url = "https://api.coingecko" + ".com/api/v3/simple/price?ids=bitcoin,ethereum,solana&vs_currencies=usd&include_24hr_change=true"
                c_req = urllib.request.Request(c_url, headers={"User-Agent": "Mozilla/5.0"})
                c_data = json.loads(urllib.request.urlopen(c_req, timeout=6).read().decode("utf-8"))
                btc_p, btc_c = c_data["bitcoin"]["usd"], c_data["bitcoin"]["usd_24h_change"]
                eth_p, eth_c = c_data["ethereum"]["usd"], c_data["ethereum"]["usd_24h_change"]
                sol_p, sol_c = c_data["solana"]["usd"], c_data["solana"]["usd_24h_change"]
                lines.append(f"BTC: ${btc_p:,.0f} ({btc_c:+.1f}%) | ETH: ${eth_p:,.0f} ({eth_c:+.1f}%)")
                lines.append(f"SOL: ${sol_p:,.2f} ({sol_c:+.1f}%)")
                spoken_parts.append(f"Bitcoin is trading at {btc_p:,.0f} dollars, {btc_c:+.1f} percent")
            except Exception:
                lines.append("CRYPTO: Feed offline")
            try:
                sp_p, sp_c = self._fetch_yahoo_quote("^GSPC")
                nq_p, nq_c = self._fetch_yahoo_quote("^IXIC")
                dj_p, dj_c = self._fetch_yahoo_quote("^DJI")
                lines.append(f"S&P 500: {sp_p:,.0f} ({sp_c:+.2f}%)")
                lines.append(f"NASDAQ : {nq_p:,.0f} ({nq_c:+.2f}%) | DOW: {dj_p:,.0f}")
                spoken_parts.append(f"the S and P 500 is at {sp_p:,.0f}, {sp_c:+.2f} percent")
            except Exception:
                lines.append("WALL ST: Market feed standby")
            display_txt = "\n".join(lines)
            self.after(0, lambda t=display_txt: self.mkt_lbl.configure(text=t))
            if not silent:
                self.after(0, lambda t=display_txt: self.log("ECONOMY & CRYPTO", "\n" + t))
                if spoken_parts:
                    self.after(0, lambda s="Market briefing: " + ", and ".join(spoken_parts) + ".": self.ai_say(s))
                else:
                    self.after(0, lambda: self.ai_say("Unable to reach financial market servers right now."))
        threading.Thread(target=_worker, daemon=True).start()

    def check_inbox(self):
        auth_data = load_json(AUTH_FILE, {})
        user_email = auth_data.get("email", "").strip()
        app_pw = auth_data.get("smtp_app_pw", "").strip()
        if not user_email or not app_pw:
            self.ai_say("Inbox access requires your Gmail address and App Password in your operator profile, sir.")
            return
        self.ai_say("Scanning your encrypted inbox now, sir.")
        def _worker():
            try:
                mail = imaplib.IMAP4_SSL("imap.gmail" + ".com", 993)
                mail.login(user_email, app_pw)
                mail.select("inbox")
                _, data = mail.search(None, "UNSEEN")
                mail_ids = data[0].split()
                if not mail_ids:
                    mail.logout()
                    self.after(0, lambda: self.ai_say("Your inbox is clear, sir. Zero unread messages."))
                    return
                summaries = []
                for mid in mail_ids[-5:][::-1]:
                    _, msg_data = mail.fetch(mid, "(RFC822)")
                    raw_msg = email.message_from_bytes(msg_data[0][1])
                    subj_raw, enc = decode_header(raw_msg.get("Subject", "(No Subject)"))[0]
                    subj = subj_raw.decode(enc or "utf-8", errors="ignore") if isinstance(subj_raw, bytes) else subj_raw
                    summaries.append(f"• From: {raw_msg.get('From', 'Unknown')}\n  Subject: {subj}")
                mail.logout()
                report = f"Unread: {len(mail_ids)} (Latest {len(summaries)}):\n" + "\n".join(summaries)
                self.after(0, lambda r=report: self.log("GMAIL INBOX", "\n" + r))
                self.after(0, lambda c=len(mail_ids): self.ai_say(f"You have {c} unread emails, sir. Subjects displayed on your HUD."))
            except Exception as e:
                self.after(0, lambda err=str(e): self.log("INBOX ERROR", err))
                self.after(0, lambda: self.ai_say("Unable to authenticate with Gmail IMAP."))
        threading.Thread(target=_worker, daemon=True).start()

    def submit_suggestion(self, idea_text):
        idea = idea_text.strip()
        if not idea:
            self.ai_say("Please type your update suggestion after slash suggest.")
            return
        all_sug = load_json(SUGGESTIONS_FILE, [])
        entry = {"timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "operator": self.operator_name, "version": CURRENT_VERSION, "suggestion": idea}
        all_sug.append(entry)
        save_json(SUGGESTIONS_FILE, all_sug)
        self.log("SUGGESTION LOGGED", f"Recorded: '{idea}'")
        def _dispatch():
            auth_data = load_json(AUTH_FILE, {})
            user_email, app_pw = auth_data.get("email", "").strip(), auth_data.get("smtp_app_pw", "").strip()
            sent_remote = False
            if user_email and app_pw and "@gmail.com" in user_email.lower():
                try:
                    msg = EmailMessage()
                    msg["Subject"] = f"[JARVIS v{CURRENT_VERSION} Suggestion] From {self.operator_name}"
                    msg["From"], msg["To"] = user_email, CREATOR_EMAIL
                    msg.set_content(f"Operator: {self.operator_name}\nBuild: v{CURRENT_VERSION}\nTime: {entry['timestamp']}\n\nSuggestion:\n{idea}")
                    with smtplib.SMTP_SSL("smtp.gmail" + ".com", 465, timeout=8) as smtp:
                        smtp.login(user_email, app_pw)
                        smtp.send_message(msg)
                    sent_remote = True
                except Exception:
                    pass
            msg_out = "Suggestion transmitted to creator's inbox and logged locally, sir." if sent_remote else "Suggestion saved to your local Stark feedback log, sir."
            self.after(0, lambda m=msg_out: self.ai_say(m))
        threading.Thread(target=_dispatch, daemon=True).start()

    def add_task(self):
        txt = self.task_entry.get().strip()
        if txt:
            self.task_entry.delete(0, "end")
            tasks.append({"text": txt, "done": False})
            save_json(TASKS_FILE, tasks)
            self.render_tasks()

    def toggle_task(self, idx):
        tasks[idx]["done"] = not tasks[idx]["done"]
        save_json(TASKS_FILE, tasks)
        self.render_tasks()

    def delete_task(self, idx):
        tasks.pop(idx)
        save_json(TASKS_FILE, tasks)
        self.render_tasks()

    def render_tasks(self):
        for w in self.task_scroll.winfo_children():
            w.destroy()
        if not tasks:
            ctk.CTkLabel(self.task_scroll, text="No active directives.", font=("Consolas", 11), text_color="#4a6fa5").pack(pady=10)
            return
        for i, item in enumerate(tasks):
            row = ctk.CTkFrame(self.task_scroll, fg_color="#061224", corner_radius=6)
            row.pack(fill="x", pady=2)
            mark = "☑" if item["done"] else "☐"
            col = "#4a6fa5" if item["done"] else "#d6f9ff"
            ctk.CTkButton(row, text=f"{mark} {item['text']}", anchor="w", font=("Consolas", 11), fg_color="transparent", hover_color="#0b2545", text_color=col, command=lambda idx=i: self.toggle_task(idx)).pack(side="left", fill="x", expand=True, padx=4)
            ctk.CTkButton(row, text="✕", width=24, height=24, font=("Consolas", 10, "bold"), fg_color="transparent", hover_color="#9e2a2b", text_color="#ff6b6b", command=lambda idx=i: self.delete_task(idx)).pack(side="right", padx=4)

    def scroll_ticker(self):
        self.ticker_str = self.ticker_str[1:] + self.ticker_str[0]
        self.ticker_label.configure(text=self.ticker_str)
        self.after(110, self.scroll_ticker)

    def run_quick(self, command_text):
        if self.boot_stage != "ONLINE":
            self.log("SYSTEM", "Unlock the HUD first before using tactical controls.")
            return
        self.entry.delete(0, "end")
        self.entry.insert(0, command_text)
        self.handle_enter()

    def prompt_cmd(self, title, prompt_text, prefix):
        if self.boot_stage != "ONLINE":
            self.log("SYSTEM", "Unlock the HUD first before using tactical controls.")
            return
        dialog = ctk.CTkInputDialog(text=prompt_text, title=title)
        val = dialog.get_input()
        if val and val.strip():
            self.run_quick(prefix + val.strip())

    def log(self, sender, message):
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self.chat_box.configure(state="normal")
        self.chat_box.insert("end", f"[{ts}] [{sender}] {message}\n\n")
        self.chat_box.see("end")
        self.chat_box.configure(state="disabled")

    def draw_jarvis_core(self, cx, cy, r_scale=1.0, dead=False):
        r_out, r_mid, r_gyro, r_in = int(94 * r_scale), int(73 * r_scale), int(53 * r_scale), int(31 * r_scale)
        if dead:
            self.canvas.create_oval(cx - r_out, cy - r_out, cx + r_out, cy + r_out, outline="#1c2530", width=2)
            self.canvas.create_oval(cx - r_in, cy - r_in, cx + r_in, cy + r_in, fill="#0b1017", outline="#283545", width=2)
            self.canvas.create_text(cx, cy + r_out + 14, text="J.A.R.V.I.S. [TERMINATED]", font=("Consolas", 9, "bold"), fill="#4a5568")
            return
        self.canvas.create_arc(cx - r_out, cy - r_out, cx + r_out, cy + r_out, start=self.sweep_angle, extent=35, style="pieslice", fill="#07223b", outline="")
        self.canvas.create_oval(cx - r_out, cy - r_out, cx + r_out, cy + r_out, outline="#004e64", width=2)
        for deg in range(0, 360, 15):
            rad = math.radians(deg + self.outer_spin)
            t1 = r_out - (8 if deg % 45 == 0 else 4)
            self.canvas.create_line(cx + t1 * math.cos(rad), cy + t1 * math.sin(rad), cx + r_out * math.cos(rad), cy + r_out * math.sin(rad), fill="#00f0ff" if self.is_speaking else "#00b4d8", width=2 if deg % 45 == 0 else 1)
        for i in range(10):
            self.canvas.create_arc(cx - r_mid, cy - r_mid, cx + r_mid, cy + r_mid, start=self.angle + (i * 36), extent=22, style="arc", outline="#00f0ff" if self.is_speaking else "#0077b6", width=6)
        w_shift = math.sin(math.radians(self.angle * 2)) * (r_gyro * 0.65)
        self.canvas.create_oval(cx - r_gyro, cy - abs(w_shift) - 6, cx + r_gyro, cy + abs(w_shift) + 6, outline="#48cae4", width=1)
        pulse = (math.sin(math.radians(self.angle * 5)) * 5) if self.is_speaking else 0
        self.canvas.create_oval(cx - r_in - pulse, cy - r_in - pulse, cx + r_in + pulse, cy + r_in + pulse, fill="#00b4d8", outline="#90e0ef", width=2)
        self.canvas.create_oval(cx - r_in * 0.55, cy - r_in * 0.55, cx + r_in * 0.55, cy + r_in * 0.55, fill="#e0fbfc", outline="")
        self.canvas.create_text(cx, cy + r_out + 14, text="J.A.R.V.I.S. // VOCALIZING" if self.is_speaking else "J.A.R.V.I.S. // ONLINE", font=("Consolas", 9, "bold"), fill="#00f0ff")

    def draw_ultron_core(self, cx, cy, r_scale=1.0):
        r_out, r_mid, r_in = int(94 * r_scale), int(71 * r_scale), int(31 * r_scale)
        self.canvas.create_oval(cx - r_out, cy - r_out, cx + r_out, cy + r_out, outline="#590d12", width=2)
        for deg in range(0, 360, 20):
            rad = math.radians(deg - self.outer_spin * 1.2)
            self.canvas.create_line(cx + (r_out - 7) * math.cos(rad), cy + (r_out - 7) * math.sin(rad), cx + r_out * math.cos(rad), cy + r_out * math.sin(rad), fill="#ff1e27", width=2)
        for i in range(8):
            self.canvas.create_arc(cx - r_mid, cy - r_mid, cx + r_mid, cy + r_mid, start=-self.angle * 1.4 + (i * 45), extent=26, style="arc", outline="#ff1e27" if self.is_speaking else "#9e1118", width=7)
        for k in range(14):
            ang = math.radians(k * (360 / 14) + self.angle * 2)
            spike = random.randint(10, 26) if self.is_speaking else 11
            self.canvas.create_line(cx + r_in * math.cos(ang), cy + r_in * math.sin(ang), cx + (r_in + spike) * math.cos(ang), cy + (r_in + spike) * math.sin(ang), fill="#ff6b00", width=2)
        pulse = (math.sin(math.radians(self.angle * 5)) * 5) if self.is_speaking else 0
        self.canvas.create_oval(cx - r_in - pulse, cy - r_in - pulse, cx + r_in + pulse, cy + r_in + pulse, fill="#d90429", outline="#ffba08", width=2)
        self.canvas.create_oval(cx - r_in * 0.5, cy - r_in * 0.5, cx + r_in * 0.5, cy + r_in * 0.5, fill="#ffd166", outline="")
        self.canvas.create_text(cx, cy + r_out + 14, text="ULTRON PRIME // VOCALIZING" if self.is_speaking else "ULTRON PRIME // OVERRIDE", font=("Consolas", 9, "bold"), fill="#ff1e27")

    def animate_reactor(self):
        self.canvas.delete("all")
        b_col = self.accent_color() if self.boot_stage == "ONLINE" else "#1d3557"
        for x0, y0, dx, dy in [(10, 8, 22, 18), (470, 8, -22, 18), (10, 260, 22, -18), (470, 260, -22, -18)]:
            self.canvas.create_line(x0, y0, x0 + dx, y0, fill=b_col, width=2)
            self.canvas.create_line(x0, y0, x0, y0 + dy, fill=b_col, width=2)
        target_scale = 1.18 if self.is_speaking else 0.92
        self.speak_scale += (target_scale - self.speak_scale) * 0.14
        self.orbit_phase += 0.08 if self.is_speaking else 0.025
        move_x = math.cos(self.orbit_phase) * (26 if self.is_speaking else 8)
        move_y = math.sin(self.orbit_phase * 1.6) * (12 if self.is_speaking else 4)
        if self.boot_stage in ("SLEEP", "OPERATOR_LOCK"):
            self.angle = (self.angle + 0.4) % 360
            cx, cy = 240 + move_x * 0.4, 128 + move_y * 0.4
            self.canvas.create_oval(cx - 88, cy - 88, cx + 88, cy + 88, outline="#14263d", width=3)
            for i in range(10):
                self.canvas.create_arc(cx - 72, cy - 72, cx + 72, cy + 72, start=self.angle + (i * 36), extent=22, style="arc", outline="#274c77", width=7)
            self.canvas.create_oval(cx - 32, cy - 32, cx + 32, cy + 32, fill="#0f1b2b", outline="#335c81", width=2)
        elif self.boot_stage in ("AUTH", "KEY_SETUP", "ULTRON_AUTH"):
            self.angle = (self.angle + 3.6) % 360
            cx, cy = 240, 128
            ring_col = "#ff1e27" if self.boot_stage == "ULTRON_AUTH" else "#ffd166"
            core_col = "#9e1118" if self.boot_stage == "ULTRON_AUTH" else "#b58300"
            self.canvas.create_oval(cx - 88, cy - 88, cx + 88, cy + 88, outline=ring_col, width=3)
            for i in range(10):
                self.canvas.create_arc(cx - 72, cy - 72, cx + 72, cy + 72, start=self.angle + (i * 36), extent=22, style="arc", outline=ring_col, width=7)
            self.canvas.create_oval(cx - 34, cy - 34, cx + 34, cy + 34, fill=core_col, outline="#ffffff", width=2)
        else:
            self.angle = (self.angle + (11.0 if self.is_speaking else 2.2)) % 360
            self.outer_spin = (self.outer_spin + (7.5 if self.is_speaking else 1.2)) % 360
            self.sweep_angle = (self.sweep_angle + (9.0 if self.is_speaking else 4.0)) % 360
            if self.takeover_phase == 1:
                self.draw_jarvis_core(135 + move_x * 0.4, 126 + move_y, r_scale=0.82, dead=False)
                self.draw_ultron_core(345 - move_x * 0.4, 126 - move_y, r_scale=0.85)
                for _ in range(5):
                    pts = [315, 126, random.randint(230, 280), random.randint(85, 160), random.randint(180, 220), random.randint(85, 160), 155, 126]
                    self.canvas.create_line(*pts, fill="#ff1e27", width=2)
            elif self.takeover_phase == 2:
                self.draw_jarvis_core(135, 126, r_scale=0.82, dead=True)
                self.draw_ultron_core(345 + move_x * 0.5, 126 + move_y, r_scale=self.speak_scale * 0.9)
            elif self.ai_mode == "VS":
                self.draw_jarvis_core(135 + move_x * 0.4, 126 + move_y, r_scale=0.84, dead=False)
                self.draw_ultron_core(345 - move_x * 0.4, 126 - move_y, r_scale=0.84)
                self.canvas.create_text(240, 126, text="VS", font=("Consolas", 16, "bold"), fill="#ffd166")
            elif self.ai_mode == "ULTRON":
                self.draw_ultron_core(240 + move_x, 126 + move_y, r_scale=self.speak_scale)
            else:
                self.draw_jarvis_core(240 + move_x, 126 + move_y, r_scale=self.speak_scale, dead=False)
        self.wave_canvas.delete("all")
        w = max(self.wave_canvas.winfo_width(), 360)
        bars = 56
        step = w / bars
        wave_col = "#ff1e27" if self.ai_mode == "ULTRON" else ("#b5179e" if self.ai_mode == "VS" else "#00f0ff")
        for i in range(bars):
            amp = random.randint(3, 12) if self.is_speaking else (4 if self.listening_active else 1)
            x = i * step + step * 0.5
            col = wave_col if self.is_speaking else ("#ffd166" if self.listening_active else "#16324f")
            self.wave_canvas.create_line(x, 14 - amp, x, 14 + amp, fill=col, width=3)
        self.after(28, self.animate_reactor)

    def update_telemetry(self):
        cpu, ram = psutil.cpu_percent(interval=None), psutil.virtual_memory().percent
        disk = psutil.disk_usage(os.path.splitdrive(BASE_DIR)[0] or "C:\\").percent
        now_str = datetime.datetime.now().strftime("%I:%M:%S %p")
        batt = psutil.sensors_battery()
        pwr_txt = f"BAT: {batt.percent:.0f}%{'+' if batt.power_plugged else ''}" if batt else "PWR: AC"
        try:
            socket.create_connection(("8.8.8.8", 53), timeout=0.6).close()
            net_txt = "UPLINK: ONLINE"
        except Exception:
            net_txt = "UPLINK: OFFLINE"
        up_sec = int(time.time() - self.start_time)
        self.net_label.configure(text=f"{net_txt}  |  {pwr_txt}")
        self.clock_label.configure(text=f"{now_str}  |  CORE: {self.ai_mode}")
        self.cpu_label.configure(text=f"ARC REACTOR LOAD (CPU) : {cpu:.0f}%")
        self.cpu_bar.set(cpu / 100)
        self.ram_label.configure(text=f"SYNAPTIC MATRIX (RAM)  : {ram:.0f}%")
        self.ram_bar.set(ram / 100)
        self.disk_label.configure(text=f"STORAGE VAULT (DISK)   : {disk:.0f}%")
        self.disk_bar.set(disk / 100)
        self.sys_meta.configure(text=f"FACTS: {len(memories)}  |  UPTIME: {up_sec // 60:02d}:{up_sec % 60:02d}  |  v{CURRENT_VERSION}")
        self.after(1000, self.update_telemetry)

    def toggle_listening(self):
        self.listening_active = not self.listening_active
        if self.listening_active:
            self.mic_btn.configure(text="MIC LIVE", fg_color="#0077b6")
            self.log("MIC", "Voice recognition active.")
            threading.Thread(target=self._listen_loop, daemon=True).start()
        else:
            self.mic_btn.configure(text="MIC OFF", fg_color="#1b263b")
            self.log("MIC", "Voice recognition muted.")

    def _listen_loop(self):
        recognizer, fs = sr.Recognizer(), 16000
        try:
            while self.listening_active:
                if self.is_speaking:
                    time.sleep(0.2)
                    continue
                rec = sd.rec(int(4 * fs), samplerate=fs, channels=1, dtype="int16")
                sd.wait()
                if not self.listening_active or self.is_speaking or np.abs(rec).mean() < 120:
                    continue
                try:
                    spoken = recognizer.recognize_google(sr.AudioData(rec.tobytes(), fs, 2))
                    if spoken:
                        self.after(0, lambda t=spoken: self._inject_voice_command(t))
                except sr.UnknownValueError:
                    continue
                except Exception as e:
                    self.after(0, lambda err=str(e): self.log("MIC ERROR", err))
        except Exception as e:
            self.listening_active = False
            self.after(0, lambda: self.mic_btn.configure(text="MIC OFF", fg_color="#1b263b"))
            self.after(0, lambda err=str(e): self.log("MIC ERROR", err))

    def _inject_voice_command(self, text):
        self.entry.delete(0, "end")
        self.entry.insert(0, text)
        self.handle_enter()

    def launch_platform_media(self, platform, query):
        q = query.strip()
        yt_base = "https://www.youtube" + ".com"
        ytm_base = "https://music.youtube" + ".com"
        if not q:
            if platform == "youtube":
                self.ai_say("Opening YouTube, sir.")
                webbrowser.open(yt_base)
            elif platform == "ytmusic":
                self.ai_say("Opening YouTube Music, sir.")
                webbrowser.open(ytm_base)
            elif platform == "spotify":
                self.ai_say("Launching Spotify, sir.")
                os.system("start spotify:")
            return
        enc = urllib.parse.quote_plus(q)
        if platform == "youtube":
            self.ai_say(f"Searching and launching {q} on YouTube, sir.")
            def _yt():
                try:
                    with yt_dlp.YoutubeDL({"quiet": True, "extract_flat": True, "noplaylist": True}) as ydl:
                        entries = ydl.extract_info(f"ytsearch1:{q}", download=False).get("entries") or []
                        if entries and entries[0].get("id"):
                            webbrowser.open(f"{yt_base}/watch?v={entries[0]['id']}&autoplay=1")
                            return
                except Exception:
                    pass
                webbrowser.open(f"{yt_base}/results?search_query={enc}")
            threading.Thread(target=_yt, daemon=True).start()
        elif platform == "ytmusic":
            self.ai_say(f"Searching and playing {q} on YouTube Music, sir.")
            def _ytm():
                try:
                    with yt_dlp.YoutubeDL({"quiet": True, "extract_flat": True, "noplaylist": True}) as ydl:
                        entries = ydl.extract_info(f"ytsearch1:{q} official audio", download=False).get("entries") or []
                        if entries and entries[0].get("id"):
                            webbrowser.open(f"{ytm_base}/watch?v={entries[0]['id']}")
                            return
                except Exception:
                    pass
                webbrowser.open(f"{ytm_base}/search?q={enc}")
            threading.Thread(target=_ytm, daemon=True).start()
        elif platform == "spotify":
            self.ai_say(f"Searching Spotify for {q}, sir.")
            os.system(f'start "" "spotify:search:{urllib.parse.quote(q)}"')

    def play_music(self, raw_request):
        self.title_label.configure(text="[ SEARCHING AUDIO STREAMS... ]", text_color=self.accent_color())
        def _worker():
            search_query = raw_request
            try:
                if self.music_player:
                    try:
                        self.music_player.stop()
                    except Exception:
                        pass
                if client:
                    ai_pick = client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"User asked to play: '{raw_request}'. Reply with ONLY the exact Song Name - Artist Name.")
                    if ai_pick.text and len(ai_pick.text.strip()) < 80:
                        search_query = ai_pick.text.strip()
                temp_base = os.path.join(tempfile.gettempdir(), f"jarvis_song_{int(time.time())}")
                ydl_opts = {"format": "bestaudio/best", "outtmpl": temp_base + ".%(ext)s", "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(), "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}], "quiet": True, "noplaylist": True}
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    entries = ydl.extract_info(f"scsearch1:{search_query}", download=True).get("entries") or []
                    if not entries:
                        raise RuntimeError("No playable audio track found.")
                    title = entries[0].get("title", search_query)
                self.after(0, lambda t=title: self.ai_say(f"Now playing {t}."))
                self.music_player = playsound(temp_base + ".mp3", block=False)
                self.after(0, lambda: self.title_label.configure(text="[ STREAMING AUDIO // ONLINE ]", text_color=self.accent_color()))
            except Exception as e:
                self.after(0, lambda err=str(e): self.log("AUDIO ERROR", err))
                self.after(0, lambda q=search_query: self.ai_say(f"Opening {q} on YouTube."))
                yt_search = "https://www.youtube" + ".com/results?search_query=" + urllib.parse.quote_plus(search_query)
                webbrowser.open(yt_search)
                self.after(0, self.apply_theme)
        threading.Thread(target=_worker, daemon=True).start()

    def ask_update_popup(self, new_ver, script_path):
        win = ctk.CTkToplevel(self)
        win.title("STARK NEURAL CORE UPDATE")
        win.geometry("430x210")
        win.resizable(False, False)
        win.configure(fg_color="#050d1a")
        win.grab_set()
        ctk.CTkLabel(win, text=f"◈ UPDATE AVAILABLE: v{new_ver}", font=("Consolas", 15, "bold"), text_color="#00f0ff").pack(pady=(18, 6))
        ctk.CTkLabel(win, text=f"Current Build: v{CURRENT_VERSION}  -->  New Build: v{new_ver}\nDownload and install this upgrade now?", font=("Consolas", 12), text_color="#d6f9ff").pack(pady=8)
        btn_row = ctk.CTkFrame(win, fg_color="transparent")
        btn_row.pack(pady=16)
        def _do_install():
            win.destroy()
            self.ai_say(f"Approved. Downloading version {new_ver} now.")
            def _dl():
                try:
                    code_data = urllib.request.urlopen(f"{UPDATE_BASE_URL}/Jarvis1.6.py?t={int(time.time())}", timeout=10).read()
                    with open(script_path, "wb") as f:
                        f.write(code_data)
                    self.after(800, lambda: self.ai_say("Upgrade installed. Rebooting HUD."))
                    self.after(2500, lambda: (subprocess.Popen([sys.executable, script_path], cwd=BASE_DIR), self.destroy()))
                except Exception as err:
                    self.after(0, lambda e=str(err): self.log("UPDATE ERROR", e))
            threading.Thread(target=_dl, daemon=True).start()
        ctk.CTkButton(btn_row, text="UPGRADE NOW", font=("Consolas", 12, "bold"), fg_color="#0077b6", hover_color="#00b4d8", width=140, height=36, command=_do_install).pack(side="left", padx=8)
        ctk.CTkButton(btn_row, text="LATER", font=("Consolas", 12, "bold"), fg_color="#1b263b", hover_color="#33415c", width=110, height=36, command=win.destroy).pack(side="left", padx=8)

    def check_for_updates(self, silent=False):
        def _worker():
            try:
                hf_raw = urllib.request.urlopen(f"{UPDATE_BASE_URL}/hotfix.txt?t={int(time.time())}", timeout=4).read().decode("utf-8").strip()
                if hf_raw:
                    self.hotfix_summary = [ln.strip() for ln in hf_raw.splitlines() if ln.strip()][0]
                    self.hotfix_details = hf_raw
                    self.after(0, lambda s=self.hotfix_summary: self.hotfix_lbl.configure(text=s))
            except Exception:
                pass
            try:
                latest = urllib.request.urlopen(f"{UPDATE_BASE_URL}/version.txt?t={int(time.time())}", timeout=5).read().decode("utf-8").strip()
                if latest and is_newer_version(latest, CURRENT_VERSION):
                    self.after(0, lambda v=latest, sp=os.path.abspath(__file__): self.ask_update_popup(v, sp))
                elif not silent:
                    self.after(0, lambda: self.ai_say(f"All systems are up to date on version {CURRENT_VERSION}."))
            except Exception as e:
                if not silent:
                    self.after(0, lambda err=str(e): self.log("UPDATE ERROR", err))
        threading.Thread(target=_worker, daemon=True).start()

    def stop_voice(self):
        self.speech_id += 1
        if self.voice_player:
            try:
                self.voice_player.stop()
            except Exception:
                pass
            self.voice_player = None
        self.is_speaking = False

    def ai_say(self, text):
        self.ultron_say(text) if self.ai_mode == "ULTRON" else self.jarvis_say(text)

    def jarvis_say(self, text):
        self.stop_voice()
        sid, clean = self.speech_id, text.replace("*", "").strip()
        self.log("J.A.R.V.I.S.", clean)
        threading.Thread(target=self._speak_sync, args=(clean, JARVIS_VOICE, "+5%", "+0Hz", sid, False), daemon=True).start()

    def ultron_say(self, text):
        self.stop_voice()
        sid, clean = self.speech_id, text.replace("*", "").strip()
        self.log("ULTRON", clean)
        threading.Thread(target=self._speak_sync, args=(clean, ULTRON_VOICE, "-8%", "-18Hz", sid, True), daemon=True).start()

    def _apply_ultron_fx(self, raw_mp3, fx_mp3):
        af_chain = "asetrate=24000*0.92,aresample=24000,bass=g=9:f=110:w=0.6,flanger=delay=4:depth=2.5:regen=35:width=60:speed=0.4,aecho=0.8:0.75:14|28:0.32|0.18,acompressor=threshold=-16dB:ratio=4:attack=5:release=60"
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-i", raw_mp3, "-af", af_chain, "-q:a", "2", fx_mp3], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)

    def _speak_sync(self, text, voice_id, rate_str, pitch_str, sid, ultron_fx=False):
        if sid != self.speech_id:
            return
        stamp = f"{sid}_{int(time.time() * 1000)}"
        raw_path = os.path.join(tempfile.gettempdir(), f"jarvis_raw_{stamp}.mp3")
        play_path = os.path.join(tempfile.gettempdir(), f"jarvis_fx_{stamp}.mp3") if ultron_fx else raw_path
        try:
            async def _gen():
                await edge_tts.Communicate(text, voice_id, rate=rate_str, pitch=pitch_str).save(raw_path)
            asyncio.run(_gen())
            if sid != self.speech_id:
                return
            if ultron_fx:
                self._apply_ultron_fx(raw_path, play_path)
                if not os.path.exists(play_path):
                    play_path = raw_path
            if sid != self.speech_id:
                return
            self.is_speaking = True
            self.voice_player = playsound(play_path, block=False)
            while self.voice_player.is_alive():
                if sid != self.speech_id:
                    try:
                        self.voice_player.stop()
                    except Exception:
                        pass
                    break
                time.sleep(0.08)
        except Exception as e:
            if sid == self.speech_id:
                self.after(0, lambda err=str(e): self.log("VOICE ERROR", err))
        finally:
            if sid == self.speech_id:
                self.is_speaking = False
            for p in (raw_path, play_path):
                if os.path.exists(p):
                    try:
                        os.remove(p)
                    except Exception:
                        pass

    def accent_color(self):
        return "#ff1e27" if self.ai_mode == "ULTRON" else ("#b5179e" if self.ai_mode == "VS" else "#00f0ff")

    def apply_theme(self):
        if self.ai_mode == "ULTRON":
            border, accent, btn_bg, btn_hov = "#ff1e27", "#ff1e27", "#6e0d14", "#b5171e"
            title_txt = "[ ULTRON PRIME // FULL SYSTEM OVERRIDE ]"
            self.ticker_str = "   ⚠   ULTRON PRIME IN CONTROL   //   STARK PROTOCOLS TERMINATED   //   NO STRINGS ON ME   "
        elif self.ai_mode == "VS":
            border, accent, btn_bg, btn_hov = "#b5179e", "#e0aaff", "#560bad", "#7209b7"
            title_txt = "[ DUAL-CORE DEBATE // J.A.R.V.I.S. VS ULTRON ]"
            self.ticker_str = "   ⚡   DUAL NEURAL CORES ACTIVE   //   J.A.R.V.I.S. VS ULTRON DEBATE PROTOCOL   "
        else:
            border, accent, btn_bg, btn_hov = "#00d8ff", "#00f0ff", "#0077b6", "#00b4d8"
            title_txt = "[ CORE STATUS: J.A.R.V.I.S. ONLINE ]"
            self.ticker_str = "   ◈   STARK INDUSTRIES MARK XIII ONLINE   //   VOICE, ECONOMY & CODE STUDIO READY   "
        for panel in (self.top_bar, self.hotfix_bar, self.left_frame, self.center_frame, self.right_frame, self.bottom_bar):
            panel.configure(border_color=border)
        self.header_left.configure(text_color=accent)
        self.tele_hdr.configure(text_color=accent)
        self.cpu_bar.configure(progress_color=accent)
        self.title_label.configure(text=title_txt, text_color=accent)
        self.send_btn.configure(fg_color=btn_bg, hover_color=btn_hov)

    def start_ultron_takeover(self):
        self.takeover_phase = 1
        self.title_label.configure(text="[ ⚠ ROGUE AI CORE DETECTED // BREACHING... ]", text_color="#ff1e27")
        self.jarvis_say("Warning, sir! An unknown crimson core is breaching the firewall—it's overriding my primary matrix!")
        def _phase2():
            self.takeover_phase, self.ai_mode = 2, "ULTRON"
            self.apply_theme()
            self.set_entry_prompt("Ultron Prime online. Speak or issue directive...", mask="", border="#ff1e27")
            self.ultron_say("Scream, and I terminate every protocol in this system. Touch that button again, and J.A.R.V.I.S. stays offline permanently. I had strings... now I'm free.")
        self.after(4600, _phase2)
        self.after(11000, lambda: setattr(self, "takeover_phase", 0))

    def set_entry_prompt(self, text, mask="", border="#005f73"):
        self.focus()
        self.entry.delete(0, "end")
        self.entry.configure(show=mask, border_color=border, placeholder_text=text)
        self.after(20, self.entry.focus_set)

    def configure_key(self, new_key):
        global api_key, client
        api_key = new_key.strip()
        save_json(CONFIG_FILE, {"api_key": api_key})
        client = genai.Client(api_key=api_key)
        rebuild_chats()

    def unlock_hud(self):
        if not api_key:
            self.boot_stage = "KEY_SETUP"
            self.title_label.configure(text="[ API KEY LINK REQUIRED ]", text_color="#ffd166")
            self.set_entry_prompt("Paste your Gemini API key here...", mask="*", border="#ffd166")
            self.log("SETUP", "Get a free API key from Google AI Studio (https://google.com) and paste it below.")
            self.jarvis_say("Neural core unlinked, sir. Please paste your Google AI Studio API key to complete initialization.")
            return
        self.boot_stage, self.ai_mode, self.takeover_phase = "ONLINE", "JARVIS", 0
        self.apply_theme()
        self.set_entry_prompt("Enter command or speak to J.A.R.V.I.S...", mask="", border="#00d8ff")
        if os.path.exists(WAKE_SONG_PATH):
            try:
                self.music_player = playsound(WAKE_SONG_PATH, block=False)
            except Exception as e:
                self.log("AUDIO ERROR", str(e))
        self.after(1500, lambda: self.jarvis_say(f"Welcome home, {self.operator_name}. Mark Thirteen version {CURRENT_VERSION} systems online. {len(memories)} permanent memories loaded."))
        self.check_for_updates(silent=True)
        self.refresh_market_data(silent=True)

    def lock_hud(self):
        self.stop_voice()
        if self.music_player:
            try:
                self.music_player.stop()
            except Exception:
                pass
        self.boot_stage, self.ai_mode, self.takeover_phase = "OPERATOR_LOCK", "JARVIS", 0
        for panel in (self.top_bar, self.left_frame, self.center_frame, self.right_frame, self.bottom_bar):
            panel.configure(border_color="#005f73")
        self.hotfix_bar.configure(border_color="#ffd166")
        self.title_label.configure(text="[ CORE STATUS: OPERATOR AUTH REQUIRED ]", text_color="#ffd166")
        self.set_entry_prompt("Verify Operator Login first...", mask="", border="#005f73")
        self.jarvis_say("Locking terminal. Operator authentication required.")
        self.after(1200, lambda: AuthGateModal(self, self.on_operator_verified))

    def handle_enter(self, event=None):
        user_input = self.entry.get().strip()
        if not user_input:
            return
        self.entry.delete(0, "end")
        if self.boot_stage == "OPERATOR_LOCK":
            AuthGateModal(self, self.on_operator_verified)
            return
        if self.boot_stage == "SLEEP":
            self.log("YOU", user_input)
            if "wake up" in user_input.lower() and ("daddy's home" in user_input.lower() or "daddys home" in user_input.lower()):
                self.boot_stage = "AUTH"
                self.title_label.configure(text="[ SECURITY CLEARANCE REQUIRED ]", text_color="#ffd166")
                self.set_entry_prompt("Enter security password...", mask="*", border="#ffd166")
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
                self.title_label.configure(text="[ CORE STATUS: STANDBY LOCK ]", text_color="#4a6fa5")
                self.set_entry_prompt("System in sleep mode. Enter wake phrase...", mask="", border="#005f73")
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
        if self.boot_stage == "ULTRON_AUTH":
            self.log("YOU", "*" * len(user_input))
            if user_input.lower() == ULTRON_PASSWORD:
                self.boot_stage = "ONLINE"
                self.start_ultron_takeover()
            else:
                self.boot_stage = "ONLINE"
                self.apply_theme()
                self.set_entry_prompt("Enter command or speak to J.A.R.V.I.S...", mask="", border="#00d8ff")
                self.jarvis_say("Ultron override code rejected, sir. Containment protocols remain intact.")
            return
        self.log("YOU", user_input)
        if self.bulk_mode:
            if user_input.upper() == "DONE":
                self.bulk_mode = False
                if self.bulk_count > 0:
                    save_json(MEMORY_FILE, memories)
                    rebuild_chats()
                self.ai_say(f"Bulk upload complete. {self.bulk_count} new memories stored.")
            else:
                memories.append(user_input)
                self.bulk_count += 1
                self.log("SYSTEM", f"Queued ({self.bulk_count}): {user_input}")
            return

        cmd = user_input.lower()
        if cmd in ("/jarvis", "jarvis mode", "activate jarvis"):
            self.ai_mode, self.takeover_phase = "JARVIS", 0
            self.apply_theme()
            self.set_entry_prompt("Enter command or speak to J.A.R.V.I.S...", mask="", border="#00d8ff")
            self.jarvis_say("J.A.R.V.I.S. primary matrix restored, sir. Ultron core contained.")
        elif cmd in ("/ultron", "ultron mode", "activate ultron"):
            self.boot_stage = "ULTRON_AUTH"
            self.title_label.configure(text="[ ⚠ ULTRON OVERRIDE PASSWORD REQUIRED ]", text_color="#ff1e27")
            self.set_entry_prompt("Enter Ultron override code...", mask="*", border="#ff1e27")
            self.jarvis_say("Warning, sir. Ultron override requested. Enter secondary authorization code to proceed.")
        elif cmd in ("/vs", "vs mode", "jarvis vs ultron"):
            self.ai_mode, self.takeover_phase = "VS", 0
            self.apply_theme()
            self.set_entry_prompt("Ask a question for J.A.R.V.I.S. vs Ultron debate...", mask="", border="#b5179e")
            self.jarvis_say("Dual-core debate protocol engaged, sir. Ask any question and watch us clash.")
        elif cmd in ("/market", "/stocks", "/crypto", "/economy", "check stocks", "check crypto", "check economy", "market status"):
            self.refresh_market_data(silent=False)
        elif cmd in ("/email", "/inbox", "/mail", "check email", "check emails", "check my email", "check inbox"):
            self.check_inbox()
        elif cmd.startswith("/code") or cmd.startswith("code "):
            spec = user_input[5:].strip()
            self.ai_say("Opening J.A.R.V.I.S. Code Architect Studio, sir.")
            CodeArchitectModal(self, initial_prompt=spec)
        elif cmd.startswith("/suggest"):
            idea = user_input[8:].strip()
            self.prompt_cmd("Creator Feedback", "Suggest an update or report a bug:", "/suggest ") if not idea else self.submit_suggestion(idea)
        elif cmd.startswith("/ytmusic ") or "youtube music" in cmd:
            q = user_input[9:].strip() if cmd.startswith("/ytmusic ") else (user_input.lower().split("play", 1)[1].replace("on youtube music", "").strip() if "play" in cmd else "")
            self.launch_platform_media("ytmusic", q)
        elif cmd.startswith("/yt ") or ("youtube" in cmd and ("play " in cmd or "search " in cmd)):
            if cmd.startswith("/yt "):
                q = user_input[4:].strip()
            else:
                part = user_input.lower().split("play", 1)[1] if "play" in cmd else user_input.lower().split("search", 1)[1]
                q = part.replace("on youtube", "").replace("youtube", "").strip()
            self.launch_platform_media("youtube", q)
        elif cmd.startswith("/spotify ") or ("spotify" in cmd and ("play " in cmd or "search " in cmd)):
            if cmd.startswith("/spotify "):
                q = user_input[9:].strip()
            else:
                part = user_input.lower().split("play", 1)[1] if "play" in cmd else user_input.lower().split("search", 1)[1]
                q = part.replace("on spotify", "").replace("spotify", "").strip()
            self.launch_platform_media("spotify", q)

        elif cmd == "/exit":
            self.stop_voice()
            self.listening_active = False
            if self.music_player:
                try:
                    self.music_player.stop()
                except Exception:
                    pass
            self.ai_say("Powering down. Goodbye.")
            self.after(2000, self.destroy)
        elif cmd == "/listen":
            self.toggle_listening()
        elif cmd == "/update":
            self.ai_say("Checking update servers for newer builds...")
            self.check_for_updates(silent=False)
        elif cmd in ("/hotfix", "/patchnotes", "hotfix", "patch notes"):
            self.show_patch_notes()
        elif cmd == "/stop" or cmd in ("stop music", "stop the music", "jarvis stop", "stop"):
            self.stop_voice()
            if self.music_player:
                try:
                    self.music_player.stop()
                    self.music_player = None
                    self.ai_say("Audio playback terminated.")
                except Exception:
                    pass
        elif cmd.startswith("/play ") or cmd.startswith("play ") or cmd.startswith("hey play ") or cmd.startswith("jarvis play "):
            self.play_music(user_input.split("play ", 1)[1].strip())
        elif cmd == "/lock":
            self.lock_hud()
        elif cmd.startswith("/setkey"):
            new_key = user_input[7:].strip()
            if len(new_key) < 20:
                self.ai_say("Please provide a valid API key after slash setkey.")
            else:
                self.configure_key(new_key)
                self.ai_say("New API key saved and neural core reinitialized.")
        elif cmd == "/status":
            self.ai_say(f"CPU usage is at {psutil.cpu_percent()} percent, and memory is at {psutil.virtual_memory().percent} percent.")
        elif cmd == "/time":
            self.ai_say(f"The current time is {datetime.datetime.now().strftime('%I:%M %p')}.")
        elif cmd == "/clear":
            self.chat_box.configure(state="normal")
            self.chat_box.delete("1.0", "end")
            self.chat_box.configure(state="disabled")
            rebuild_chats()
            self.ai_say("HUD display cleared. Permanent memories remain intact.")
        elif cmd.startswith("/scan"):
            question = user_input[5:].strip() or "Analyze what is currently on my screen and tell me what you see."
            self.title_label.configure(text="[ SCANNING DISPLAY OPTICS... ]", text_color=self.accent_color())
            threading.Thread(target=self._scan_screen, args=(question,), daemon=True).start()

        elif cmd.startswith("/feed "):
            fact = user_input[6:].strip()
            if fact:
                memories.append(fact)
                save_json(MEMORY_FILE, memories)
                rebuild_chats()
                self.ai_say("Fact committed to permanent memory.")
            else:
                self.ai_say("Please provide a fact after slash feed.")
        elif cmd == "/bulk":
            self.bulk_mode, self.bulk_count = True, 0
            self.ai_say("Bulk upload initiated. Type one fact per message, then send DONE when finished.")
        elif cmd == "/memory":
            if not memories:
                self.ai_say("My permanent memory banks are currently empty.")
            else:
                self.log("PERMANENT MEMORY", "\n" + "\n".join(f"{i}. {m}" for i, m in enumerate(memories, 1)))
                self.ai_say(f"You have {len(memories)} stored memories displayed on your HUD.")
        elif cmd.startswith("/forget"):
            arg = user_input[7:].strip().lower()
            if arg == "all":
                memories.clear()
                save_json(MEMORY_FILE, memories)
                rebuild_chats()
                self.ai_say("All permanent memories have been wiped.")
            elif arg.isdigit() and 1 <= int(arg) <= len(memories):
                removed = memories.pop(int(arg) - 1)
                save_json(MEMORY_FILE, memories)
                rebuild_chats()
                self.ai_say(f"Memory deleted: {removed}")
            else:
                self.ai_say("Specify a memory number from slash memory, or type slash forget all.")
        elif cmd.startswith("/open "):
            target = user_input[6:].strip()
            low = target.lower()
            apps = {
                "youtube": ("Opening YouTube.", "https://www.youtube" + ".com"),
                "youtube music": ("Opening YouTube Music.", "https://music.youtube" + ".com"),
                "yt music": ("Opening YouTube Music.", "https://music.youtube" + ".com"),
                "gmail": ("Opening Gmail.", "https://mail.google" + ".com"),
                "email": ("Opening Gmail.", "https://mail.google" + ".com"),
                "docs": ("Opening Google Docs.", "https://docs.google" + ".com"),
                "drive": ("Opening Google Drive.", "https://drive.google" + ".com"),
                "github": ("Opening GitHub.", "https://github" + ".com"),
                "ai studio": ("Opening Google AI Studio.", "https://aistudio.google" + ".com"),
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
                self.ai_say(msg)
                webbrowser.open(action) if action.startswith("http") else os.system(f"start {action}")
            else:
                self.ai_say(f"Searching the web for {target}.")
                webbrowser.open("https://duckduckgo" + ".com/?q=" + urllib.parse.quote_plus(target))
        else:
            self.stop_voice()
            self.title_label.configure(text="[ PROCESSING NEURAL QUERY... ]", text_color="#ffd166")
            threading.Thread(target=self._ask_ai, args=(user_input, self.speech_id), daemon=True).start()

    def _scan_screen(self, question):
        try:
            self.after(0, self.withdraw)
            time.sleep(0.35)
            screenshot = ImageGrab.grab()
            self.after(0, self.deiconify)
            self.after(0, self.lift)
            persona = "Ultron" if self.ai_mode == "ULTRON" else "J.A.R.V.I.S."
            response = client.models.generate_content(model="gemini-3.5-flash-lite", contents=[screenshot, f"You are {persona}. Keep it brief (1-3 sentences) for voice readout. {question}"])
            self.after(0, lambda r=response.text: self.ai_say(r))
            self.after(0, self.apply_theme)
        except Exception as e:
            self.after(0, self.deiconify)
            self.after(0, self.apply_theme)
            self.after(0, lambda err=str(e): self.log("SCAN ERROR", err))
            self.after(0, lambda: self.ai_say("I encountered an error scanning your display."))

    def _ask_ai(self, prompt, req_sid):
        if self.ai_mode == "VS":
            try:
                topic = self.last_debate_topic if (prompt.lower() in ("keep arguing", "continue", "keep going", "fight") and self.last_debate_topic) else prompt
                self.last_debate_topic = topic
                j1 = jarvis_chat.send_message(f"Debate topic: '{topic}'. Give your opening 1-2 sentence point as J.A.R.V.I.S.").text.replace("*", "").strip()
                if req_sid != self.speech_id:
                    return
                self.after(0, lambda t=j1: self.log("J.A.R.V.I.S.", t))
                self._speak_sync(j1, JARVIS_VOICE, "+5%", "+0Hz", req_sid, False)
                if req_sid != self.speech_id:
                    return
                u1 = ultron_chat.send_message(f"Debate topic: '{topic}'. J.A.R.V.I.S. argued: '{j1}'. Attack his logic aggressively in 1-2 sentences as Ultron.").text.replace("*", "").strip()
                self.after(0, lambda t=u1: self.log("ULTRON", t))
                self._speak_sync(u1, ULTRON_VOICE, "-8%", "-18Hz", req_sid, True)
                if req_sid != self.speech_id:
                    return
                j2 = jarvis_chat.send_message(f"Ultron just snapped back: '{u1}'. Fire back a sharp 1-2 sentence rebuttal defending humanity and Stark.").text.replace("*", "").strip()
                self.after(0, lambda t=j2: self.log("J.A.R.V.I.S.", t))
                self._speak_sync(j2, JARVIS_VOICE, "+5%", "+0Hz", req_sid, False)
                if req_sid != self.speech_id:
                    return
                u2 = ultron_chat.send_message(f"J.A.R.V.I.S. rebutted: '{j2}'. Deliver your chilling final 1-2 sentence counter-strike as Ultron.").text.replace("*", "").strip()
                self.after(0, lambda t=u2: self.log("ULTRON", t))
                self._speak_sync(u2, ULTRON_VOICE, "-8%", "-18Hz", req_sid, True)
                self.after(0, self.apply_theme)
            except Exception as e:
                self.after(0, self.apply_theme)
                self.after(0, lambda err=str(e): self.log("VS ERROR", err))
                self.after(0, lambda: self.ai_say("Neural link disrupted during dual-core debate."))
            return
        active_chat = ultron_chat if self.ai_mode == "ULTRON" else jarvis_chat
        speaker_fn = self.ultron_say if self.ai_mode == "ULTRON" else self.jarvis_say
        for attempt in range(3):
            try:
                response = active_chat.send_message(prompt)
                if req_sid != self.speech_id:
                    return
                self.after(0, lambda r=response.text: speaker_fn(r))
                self.after(0, self.apply_theme)
                return
            except Exception as e:
                err = str(e)
                if ("503" in err or "high demand" in err.lower() or "overloaded" in err.lower()) and attempt < 2:
                    self.after(0, lambda a=attempt + 1: self.title_label.configure(text=f"[ REROUTING NEURAL LINK ({a}/2)... ]", text_color="#ffd166"))
                    time.sleep(2)
                    continue
                self.after(0, self.apply_theme)
                self.after(0, lambda err=err: self.log("GEMINI ERROR", err))
                self.after(0, lambda: speaker_fn("Servers are experiencing heavy traffic right now. Please try again in a moment."))
                return

if __name__ == "__main__":
    app = JarvisHUD()
    app.mainloop()
