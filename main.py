import sys
import time
import threading
import os
import random
import json
import subprocess
import shutil
import re
import webbrowser
import urllib.request
from RealtimeTTS import TextToAudioStream, PiperEngine, PiperVoice
import speech_recognition as sr
from pynput import keyboard
from system_stats import SystemMonitor

# Handle Display Environment for Linux
if "DISPLAY" not in os.environ:
    os.environ["DISPLAY"] = ":0"

try:
    import pyautogui
except Exception as e:
    print(f"Vision Warning: pyautogui failed to load ({e}). Vision disabled.")
    pyautogui = None

from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QThread
from PyQt6.QtGui import QPixmap, QAction
from PyQt6.QtWidgets import (QApplication, QMainWindow, QLabel, QDialog, QVBoxLayout, 
                             QLineEdit, QTextEdit, QMenu, QSlider, QCheckBox, QFormLayout, 
                             QPushButton, QWidget, QComboBox, QTabWidget, QGroupBox, QTableWidget, 
                             QTableWidgetItem, QHBoxLayout, QHeaderView, QSpinBox)
import ollama
from memory import MemoryManager

# -------------------------------------------------------------------------
# VOICE ENGINE (Piper for speed & compatibility)
# -------------------------------------------------------------------------
try:
    print("Initializing Piper TTS...")
    voice_obj = PiperVoice(
        model_file="piper_tts/en_US-kathleen-low.onnx",
        config_file="piper_tts/en_US-kathleen-low.onnx.json"
    )
    
    # Dynamic path selection for Windows vs Linux
    piper_binary = "piper.exe" if os.name == "nt" else "piper"
    piper_path = os.path.join("piper_tts", "piper", piper_binary)

    TTS_ENGINE = PiperEngine(
        piper_path=piper_path,
        voice=voice_obj
    )
    # Stream might fail if no audio device is found (headless/server)
    try:
        TTS_STREAM = TextToAudioStream(TTS_ENGINE)
        print("TTS Engine Loaded Successfully.")
    except Exception as audio_error:
        print(f"TTS Warning: Audio output device not found ({audio_error}). Voice disabled.")
        TTS_STREAM = None
        
except Exception as e:
    print(f"TTS Init Failed: {e}")
    TTS_STREAM = None

def speak(text):
    if TTS_STREAM:
        # Run in thread so it doesn't block UI
        def play_audio():
            try:
                TTS_STREAM.feed(text).play()
            except Exception as e:
                print(f"Audio Playback Error: {e}")

        threading.Thread(target=play_audio, daemon=True).start()
    else:
        print(f"SILENT: {text}")

# -------------------------------------------------------------------------
# THE VISION BRAIN (Background Thread for Seeing)
# -------------------------------------------------------------------------
class VisionBrain(QThread):
    observation_ready = pyqtSignal(str, str) # type (SPEAK/SILENT), content

    def __init__(self, model_name="llama3.2-vision"):
        super().__init__()
        self.model_name = model_name

    def run(self):
        if not pyautogui:
            return

        try:
            # 1. Take a screenshot
            screenshot = pyautogui.screenshot()
            
            # Check if image is basically black/empty
            extrema = screenshot.convert("L").getextrema()
            if extrema == (0, 0):
                return

            # Save to buffer
            screenshot.save("vision_cache.png")
            
            # 2. Ask Llama 3.2 Vision with "Agency"
            # We ask it to judge if the content is worth interrupting the user for.
            prompt = (
                "You are a desktop companion. Look at the user's screen. "
                "1. Identify what they are doing (coding, gaming, watching video, idle). "
                "2. Decide if you should make a comment. "
                "   - If it's boring (static text, spreadsheets), stay SILENT. "
                "   - If it's interesting (YouTube, Game, Error message), SPEAK. "
                "   - If you SPEAK, write a short, 1-sentence sassy or cute remark. "
                "FORMAT YOUR RESPONSE EXACTLY LIKE THIS: "
                "'DECISION: [SPEAK or SILENT] || [Your Comment]'"
            )
            
            response = ollama.chat(model=self.model_name, messages=[{
                'role': 'user',
                'content': prompt,
                'images': ['vision_cache.png']
            }])
            
            content = response['message']['content']
            
            # Parse the response
            if "||" in content:
                decision, text = content.split("||", 1)
                decision = decision.replace("DECISION:", "").strip()
                text = text.strip()
            else:
                # Fallback if model messes up format
                decision = "SILENT"
                text = content

            self.observation_ready.emit(decision, text)
            
        except Exception as e:
            print(f"Vision Error: {e}")

# -------------------------------------------------------------------------
# THE BRAIN (Background Thread for Chat)
# -------------------------------------------------------------------------
class AIBrain(QThread):
    response_ready = pyqtSignal(str)

    def __init__(self, user_input, chat_history, memory_manager, system_stats=None, pet_name="Digit", system_prompt=None, model_name="llama3.2"):
        super().__init__()
        self.user_input = user_input
        self.chat_history = chat_history
        self.memory = memory_manager
        self.system_stats = system_stats
        self.model_name = model_name
        
        base = system_prompt if system_prompt else "You are a desktop companion. Keep answers short, cute, and slightly sassy."
        self.base_system_prompt = f"Your name is {pet_name}. {base}"

    def run(self):
        try:
            # 1. Retrieve relevant memories
            relevant_memories = self.memory.get_relevant_context(self.user_input)
            context_str = "\n".join(f"- {m}" for m in relevant_memories)
            
            # 2. Construct System Prompt with Context
            system_message = self.base_system_prompt
            
            # Add System Stats (SENSES)
            if self.system_stats:
                system_message += f"\n\n{self.system_stats}"
            
            # Add Tool Instructions
            system_message += (
                "\n\nTOOLS AVAILABLE:\n"
                "Output these EXACT tokens to perform actions:\n"
                "{{MEDIA_PLAY_PAUSE}} - Toggle play/pause\n"
                "{{MEDIA_NEXT}} - Skip song\n"
                "{{MEDIA_PREV}} - Previous song\n"
                "{{MEDIA_VOL_UP}} - Increase volume\n"
                "{{MEDIA_VOL_DOWN}} - Decrease volume\n"
                "{{OPEN_APP: name}} - Open app\n"
                "{{CLOSE_APP: name}} - Close app\n"
                "{{GO_TO_SLEEP}} - Enter sleep mode\n"
                "{{REMIND: seconds text}} - Set reminder (e.g., {{REMIND: 300 Check oven}})\n"
                "{{SEARCH: query}} - Search Google (e.g., {{SEARCH: latest news}})\n"
                "{{WEATHER: location}} - Check weather (e.g., {{WEATHER: London}})\n"
                "Example: 'Okay, setting a timer! {{REMIND: 60 Tea is ready}}'"
            )

            if context_str:
                system_message += f"\n\nHere are some things I remember relevant to this:\n{context_str}"

            # 3. Build Message List (History + Current)
            # We create a temporary list for this specific API call
            # user_input is already in chat_history from ChatBubble, so we don't add it again.
            messages = [{'role': 'system', 'content': system_message}] + self.chat_history

            response = ollama.chat(model=self.model_name, messages=messages)
            reply = response['message']['content']

            # 4. Save to Memory (Long-term)
            # We save the pair: User input + AI response
            full_interaction = f"User: {self.user_input}\nAI: {reply}"
            self.memory.add_memory(full_interaction)

            self.response_ready.emit(reply)
        except Exception as e:
            self.response_ready.emit(f"Error: {e}")

# -------------------------------------------------------------------------
# EAR (Background Thread for Listening)
# -------------------------------------------------------------------------
class AudioListener(QThread):
    transcription_ready = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def run(self):
        recognizer = sr.Recognizer()
        with sr.Microphone() as source:
            print("Listening...")
            # Adjust for ambient noise briefly
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            try:
                audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)
                print("Processing audio...")
                text = recognizer.recognize_google(audio)
                self.transcription_ready.emit(text)
            except sr.WaitTimeoutError:
                self.error_occurred.emit("No speech detected.")
            except sr.UnknownValueError:
                self.error_occurred.emit("I couldn't understand that.")
            except Exception as e:
                self.error_occurred.emit(f"Audio Error: {e}")

# -------------------------------------------------------------------------
# SETTINGS UI
# -------------------------------------------------------------------------
class SettingsDialog(QDialog):
    def __init__(self, parent=None, config=None):
        super().__init__(parent)
        self.setWindowTitle("Brain Surgery (Settings)")
        self.resize(500, 500)
        self.config = config or {}
        
        layout = QVBoxLayout()
        self.tabs = QTabWidget()
        
        # --- TAB 1: BEHAVIOR ---
        behavior_tab = QWidget()
        behavior_layout = QFormLayout()
        
        self.boredom_slider = QSlider(Qt.Orientation.Horizontal)
        self.boredom_slider.setRange(0, 20)
        self.boredom_slider.setValue(self.config.get("boredom_rate", 5))
        behavior_layout.addRow("Boredom Rate (0-20):", self.boredom_slider)

        self.idle_timeout = QSpinBox()
        self.idle_timeout.setRange(0, 60)
        self.idle_timeout.setValue(int(self.config.get("idle_timeout", 5)))
        self.idle_timeout.setSuffix(" min")
        self.idle_timeout.setSpecialValueText("Disabled")
        behavior_layout.addRow("Idle Timeout:", self.idle_timeout)

        behavior_tab.setLayout(behavior_layout)
        self.tabs.addTab(behavior_tab, "Behavior")
        
        # --- TAB 2: AUDIO ---
        audio_tab = QWidget()
        audio_layout = QFormLayout()
        
        self.mic_mode = QComboBox()
        self.mic_mode.addItems(["Manual (Right Click)", "Hotkey (Ctrl+Shift+L)", "Open Mic (Continuous)"])
        current_mode = self.config.get("mic_mode", "Manual (Right Click)")
        self.mic_mode.setCurrentText(current_mode)
        audio_layout.addRow("Microphone Mode:", self.mic_mode)
        
        self.chk_continuous = QCheckBox("Continuous Conversation")
        self.chk_continuous.setChecked(self.config.get("continuous_conversation", False))
        audio_layout.addRow("Conversation Mode:", self.chk_continuous)
        
        self.tts_speed = QSlider(Qt.Orientation.Horizontal)
        self.tts_speed.setRange(50, 150)
        self.tts_speed.setValue(int(self.config.get("tts_speed", 100)))
        audio_layout.addRow("Voice Speed (%):", self.tts_speed)

        audio_tab.setLayout(audio_layout)
        self.tabs.addTab(audio_tab, "Audio")
        
        # --- TAB 3: SYSTEM (New) ---
        sys_tab = QWidget()
        sys_layout = QFormLayout()
        
        self.chk_logging = QCheckBox("Enable Historical Logging (CSV)")
        self.chk_logging.setChecked(self.config.get("enable_logging", False))
        sys_layout.addRow("Stat Tracking:", self.chk_logging)
        
        sys_tab.setLayout(sys_layout)
        self.tabs.addTab(sys_tab, "System")
        
        # --- TAB 4: PERSONALITY ---
        persona_tab = QWidget()
        persona_layout = QVBoxLayout()
        
        persona_layout.addWidget(QLabel("Pet Name:"))
        self.pet_name_input = QLineEdit()
        self.pet_name_input.setText(self.config.get("pet_name", "Digit"))
        persona_layout.addWidget(self.pet_name_input)

        persona_layout.addWidget(QLabel("System Persona:"))
        self.system_prompt = QTextEdit()
        self.system_prompt.setPlaceholderText("You are a helpful assistant...")
        self.system_prompt.setText(self.config.get("system_prompt", "You are a desktop companion. Keep answers short, cute, and slightly sassy."))
        persona_layout.addWidget(self.system_prompt)
        
        persona_tab.setLayout(persona_layout)
        self.tabs.addTab(persona_tab, "Personality")
        
        # --- TAB 4: APPS (New) ---
        apps_tab = QWidget()
        apps_layout = QVBoxLayout()
        
        apps_layout.addWidget(QLabel("Trusted Apps (Voice Command -> System Command)"))
        
        self.apps_table = QTableWidget()
        self.apps_table.setColumnCount(2)
        self.apps_table.setHorizontalHeaderLabels(["Voice Trigger", "System Command"])
        self.apps_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        # Populate Table
        apps_map = self.config.get("apps_map", {})
        self.apps_table.setRowCount(len(apps_map))
        for i, (key, val) in enumerate(apps_map.items()):
            self.apps_table.setItem(i, 0, QTableWidgetItem(key))
            self.apps_table.setItem(i, 1, QTableWidgetItem(val))
            
        apps_layout.addWidget(self.apps_table)
        
        # Buttons
        btn_layout = QHBoxLayout()
        self.btn_add_app = QPushButton("Add App")
        self.btn_add_app.clicked.connect(self.add_app_row)
        self.btn_remove_app = QPushButton("Remove Selected")
        self.btn_remove_app.clicked.connect(self.remove_app_row)
        btn_layout.addWidget(self.btn_add_app)
        btn_layout.addWidget(self.btn_remove_app)
        
        apps_layout.addLayout(btn_layout)
        apps_tab.setLayout(apps_layout)
        self.tabs.addTab(apps_tab, "Apps")

        # --- TAB 5: MODELS ---
        models_tab = QWidget()
        models_layout = QFormLayout()

        # Fetch Models via API (More robust than library)
        self.available_models = []
        try:
            with urllib.request.urlopen("http://localhost:11434/api/tags") as response:
                if response.status == 200:
                    data = json.loads(response.read().decode())
                    # API returns {"models": [{"name": "...", ...}, ...]}
                    self.available_models = [m["name"] for m in data.get("models", [])]
                else:
                    print(f"Ollama API Error: {response.status}")
        except Exception as e:
            print(f"Error fetching models from API: {e}")
            # Fallback
            self.available_models = ["llama3.2:latest", "llama3.2-vision:latest"]
            
        # Ensure current config values are in the list even if fetch failed or they are custom
        current_chat = self.config.get("chat_model", "llama3.2")
        current_vision = self.config.get("vision_model", "llama3.2-vision")
        
        if current_chat not in self.available_models:
            self.available_models.append(current_chat)
        if current_vision not in self.available_models:
            self.available_models.append(current_vision)

        self.available_models = sorted(list(set(self.available_models)))

        self.combo_chat_model = QComboBox()
        self.combo_chat_model.addItems(self.available_models)
        self.combo_chat_model.setEditable(True) # Allow custom entry if needed
        self.combo_chat_model.setCurrentText(current_chat)
        models_layout.addRow("Chat Model:", self.combo_chat_model)

        self.combo_vision_model = QComboBox()
        self.combo_vision_model.addItems(self.available_models)
        self.combo_vision_model.setEditable(True)
        self.combo_vision_model.setCurrentText(current_vision)
        models_layout.addRow("Vision Model:", self.combo_vision_model)

        models_tab.setLayout(models_layout)
        self.tabs.addTab(models_tab, "Models")
        
        layout.addWidget(self.tabs)
        
        # --- SAVE BUTTON ---
        self.save_btn = QPushButton("Save & Apply")
        self.save_btn.clicked.connect(self.save_settings)
        layout.addWidget(self.save_btn)
        
        self.setLayout(layout)

    def add_app_row(self):
        row = self.apps_table.rowCount()
        self.apps_table.insertRow(row)
        self.apps_table.setItem(row, 0, QTableWidgetItem("new_app"))
        self.apps_table.setItem(row, 1, QTableWidgetItem("command"))

    def remove_app_row(self):
        row = self.apps_table.currentRow()
        if row >= 0:
            self.apps_table.removeRow(row)

    def save_settings(self):
        # Update Config
        self.config["pet_name"] = self.pet_name_input.text()
        self.config["idle_timeout"] = self.idle_timeout.value()
        self.config["boredom_rate"] = self.boredom_slider.value()
        self.config["continuous_conversation"] = self.chk_continuous.isChecked()
        self.config["mic_mode"] = self.mic_mode.currentText()
        self.config["tts_speed"] = self.tts_speed.value()
        self.config["system_prompt"] = self.system_prompt.toPlainText()
        self.config["enable_logging"] = self.chk_logging.isChecked()
        self.config["chat_model"] = self.combo_chat_model.currentText()
        self.config["vision_model"] = self.combo_vision_model.currentText()
        
        # Rebuild Apps Map
        new_apps_map = {}
        for i in range(self.apps_table.rowCount()):
            key_item = self.apps_table.item(i, 0)
            val_item = self.apps_table.item(i, 1)
            if key_item and val_item:
                new_apps_map[key_item.text().strip()] = val_item.text().strip()
        self.config["apps_map"] = new_apps_map
        
        # Apply to Parent immediately
        if self.parent():
            self.parent().apply_settings(self.config)
            
        self.accept()

# -------------------------------------------------------------------------
# THE CHAT BUBBLE (Pop-up UI)
# -------------------------------------------------------------------------
class ChatBubble(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setStyleSheet("background-color: #ffffff; color: #333; border: 1px solid #ccc; border-radius: 10px;")
        self.resize(300, 400)
        
        self.layout = QVBoxLayout()
        self.layout.setContentsMargins(10, 10, 10, 10)
        
        self.history = QTextEdit()
        self.history.setReadOnly(True)
        self.history.setStyleSheet("border: none;")
        # Enable Rich Text
        self.history.setAcceptRichText(True)
        
        self.input = QLineEdit()
        self.input.setPlaceholderText("Talk to me...")
        self.input.setStyleSheet("border: 1px solid #ccc; border-radius: 15px; padding: 5px 10px;")
        self.input.returnPressed.connect(self.send_message)
        
        self.layout.addWidget(self.history)
        self.layout.addWidget(self.input)
        self.setLayout(self.layout)
        
        self.ai_thread = None
        
        # Memory & History
        self.memory_manager = MemoryManager()
        self.chat_history = [] # List of {'role': ..., 'content': ...}

    def append_message(self, sender, text):
        """Adds a styled message bubble to the chat."""
        if sender == "user":
            # Right aligned, Greenish
            html = (
                f'<div style="text-align: right; margin-bottom: 5px;">'
                f'<span style="background-color: #DCF8C6; color: #000; padding: 8px; border-radius: 10px; font-size: 14px;">'
                f'{text}</span></div>'
            )
        else:
            # Left aligned, Gray
            html = (
                f'<div style="text-align: left; margin-bottom: 5px;">'
                f'<span style="background-color: #F0F0F0; color: #000; padding: 8px; border-radius: 10px; font-size: 14px;">'
                f'{text}</span></div>'
            )
        
        self.history.append(html)
        # Scroll to bottom
        scrollbar = self.history.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def send_message(self):
        text = self.input.text()
        if not text: return
        
        self.append_message("user", text)
        self.input.clear()
        self.input.setDisabled(True)

        # Get System Stats if available
        sys_stats = None
        if self.parent():
            # Auto-wake if sleeping
            if self.parent().is_sleeping:
                self.parent().wake_up(force=True)
            
            self.parent().change_happiness(5) # Interaction Boost
            
            sys_stats = self.parent().system_monitor.get_ai_context_string()
            # Append Mood & Time
            current_hour = time.localtime().tm_hour
            time_of_day = "Morning" if 5 <= current_hour < 12 else "Afternoon" if 12 <= current_hour < 18 else "Evening"
            sys_stats += f"\nCONTEXT: Time is {time_of_day}. Happiness is {self.parent().happiness}/100."
            if self.parent().happiness < 30: sys_stats += " (You feel SAD/LONELY. Act depressed.)"
            elif self.parent().happiness > 80: sys_stats += " (You feel EXCITED/HAPPY. Act energetic.)"

        # Pass history and memory manager to the brain
        pet_name = "Digit"
        system_prompt = None
        chat_model = "llama3.2"
        
        if self.parent():
            pet_name = self.parent().config.get("pet_name", "Digit")
            system_prompt = self.parent().config.get("system_prompt")
            chat_model = self.parent().config.get("chat_model", "llama3.2")

        self.ai_thread = AIBrain(text, self.chat_history, self.memory_manager, sys_stats, pet_name, system_prompt, chat_model)
        self.ai_thread.response_ready.connect(self.handle_response)
        self.ai_thread.start()
        
        # Update local history with user message
        self.chat_history.append({'role': 'user', 'content': text})

    def handle_response(self, text):
        # --- TOOL PARSING ---
        # Find all occurrences of {{...}}
        tools_found = re.findall(r"\{\{.*?\}\}", text)
        
        if self.parent():
            for tool in tools_found:
                self.parent().execute_command(tool)
                text = text.replace(tool, "")
        
        text = text.strip()
        # --------------------

        self.append_message("ai", text)
        self.input.setDisabled(False)
        self.input.setFocus()
        
        # Update local history with AI response
        self.chat_history.append({'role': 'assistant', 'content': text})
        
        # Keep history short (last 10 messages) to avoid context limit issues
        if len(self.chat_history) > 10:
            self.chat_history = self.chat_history[-10:]

        # Speak the response (using Parent's mouth for animation)
        if self.parent():
            self.parent().say(text)
        else:
            speak(text)

    def hideEvent(self, event):
        if self.parent():
            self.parent().is_walking = True
        super().hideEvent(event)

import random

# -------------------------------------------------------------------------
# THE BODY (Desktop Sprite)
# -------------------------------------------------------------------------
class DesktopPet(QMainWindow):
    def __init__(self):
        super().__init__()
        
        # 1. VISUAL SETUP
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        # 2. LOAD SPRITES
        self.sprites = {}
        for name in ["idle", "thinking", "speaking", "sleeping", "sad", "excited"]:
            pix = QPixmap(f"sprites/{name}.png")
            if pix.isNull():
                print(f"Warning: sprites/{name}.png missing. Using green box.")
                pix = QPixmap(100, 100)
                pix.fill(Qt.GlobalColor.green)
            self.sprites[name] = pix

        self.current_sprite_name = "idle"
        self.label = QLabel(self)
        self.label.setPixmap(self.sprites["idle"])
        self.resize(self.sprites["idle"].size())
        
        # 3. MASKING
        self.setMask(self.sprites["idle"].mask())

        # 4. POSITIONING
        screen = QApplication.primaryScreen().geometry()
        self.x_pos = 200
        self.y_pos = screen.height() - 200
        self.move(self.x_pos, self.y_pos)
        
        # 5. BEHAVIOR
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)
        self.timer.start(50) 
        
        self.direction = 1
        self.is_walking = True
        self.chat_bubble = ChatBubble(self)

        # 6. CONSCIOUSNESS (The new Brain Loop)
        self.boredom = 0
        self.energy = 100
        self.happiness = 100
        self.is_sleeping = False
        self.vision_thread = None
        self.audio_thread = None
        self.hotkey_listener = None
        self.open_mic_active = False
        self.system_monitor = SystemMonitor()
        
        # Input Controller (for Media Keys - more reliable on Windows)
        try:
            self.keyboard_controller = keyboard.Controller()
        except Exception as e:
            print(f"Keyboard Controller Init Failed: {e}")
            self.keyboard_controller = None
        
        self.last_mouse_pos = pyautogui.position() if pyautogui else (0,0)
        self.last_activity_time = time.time()

        # Load Config
        self.config = {
            "pet_name": "Digit",
            "chat_model": "llama3.2",
            "vision_model": "llama3.2-vision",
            "idle_timeout": 5,
            "boredom_rate": 5,
            "mic_mode": "Manual (Right Click)",
            "tts_speed": 100,
            "continuous_conversation": False,
            "system_prompt": "You are a desktop companion. Keep answers short, cute, and slightly sassy.",
            "apps_map": {
                "browser": "firefox",
                "firefox": "firefox",
                "chrome": "google-chrome",
                "terminal": "gnome-terminal", 
                "calculator": "gnome-calculator",
                "files": "nautilus",
                "spotify": "spotify",
                "discord": "discord",
                "code": "code",
                "notepad": "gedit"
            }
        }
        self.load_config()
        self.apply_settings(self.config) # Apply initial settings
        
        # Load State (Soul)
        self.load_state()
        
        # Life Timer
        self.life_timer = QTimer(self)
        self.life_timer.timeout.connect(self.life_tick)
        self.life_timer.start(5000) 

    def load_config(self):
        if os.path.exists("config.json"):
            try:
                with open("config.json", "r") as f:
                    saved = json.load(f)
                    # Merge saved config into default (preserves new keys if defaults updated)
                    self.config.update(saved)
            except Exception as e:
                print(f"Config Load Error: {e}")

    def load_state(self):
        if os.path.exists("pet_state.json"):
            try:
                with open("pet_state.json", "r") as f:
                    state = json.load(f)
                    self.energy = state.get("energy", 100)
                    self.happiness = state.get("happiness", 100)
                    self.boredom = state.get("boredom", 0)
                    last_seen = state.get("last_seen", time.time())
                    
                    # Offline Calculation
                    elapsed = time.time() - last_seen
                    hours_passed = elapsed / 3600
                    
                    # Recharge Energy (20 per hour)
                    recharge = int(hours_passed * 20)
                    self.energy = min(100, self.energy + recharge)
                    
                    # Decay Happiness (5 per hour) - It missed you!
                    loneliness = int(hours_passed * 5)
                    self.happiness = max(0, self.happiness - loneliness)
                    
                    print(f"Soul Loaded: Offline for {hours_passed:.1f}h.")
                    print(f"  - Recharged {recharge}% Energy.")
                    print(f"  - Lost {loneliness}% Happiness.")
                    print(f"  - Current: Energy={self.energy}, Happiness={self.happiness}")
            except Exception as e:
                print(f"State Load Error: {e}")

    def save_state(self):
        state = {
            "energy": self.energy,
            "happiness": self.happiness,
            "boredom": self.boredom,
            "last_seen": time.time()
        }
        try:
            with open("pet_state.json", "w") as f:
                json.dump(state, f, indent=4)
            print("Soul Saved.")
        except Exception as e:
            print(f"State Save Error: {e}")

    def closeEvent(self, event):
        self.save_state()
        super().closeEvent(event)

    def apply_settings(self, new_config):
        self.config = new_config
        self.boredom_rate = self.config["boredom_rate"]
        
        # Apply System Logging
        if self.system_monitor:
            self.system_monitor.set_logging(self.config.get("enable_logging", False))
        
        # Save to disk
        with open("config.json", "w") as f:
            json.dump(self.config, f, indent=4)
            
        # Apply Mic Mode
        mode = self.config["mic_mode"]
        print(f"Applying Mic Mode: {mode}")
        
        # Reset Listeners
        if self.hotkey_listener:
            self.hotkey_listener.stop()
            self.hotkey_listener = None
        self.open_mic_active = False
        
        if "Hotkey" in mode:
            self.setup_hotkey()
        elif "Open Mic" in mode:
            self.open_mic_active = True
            QTimer.singleShot(1000, self.open_mic_loop) # Start loop

    def setup_hotkey(self):
        def on_activate():
            print("Hotkey Triggered!")
            # We need to trigger this on the main thread
            # pynput runs on a separate thread. 
            # QMetaObject.invokeMethod is one way, or we use a flag.
            # Simplest safe way in PyQt without complex signals setup in this snippet:
            # We'll just call start_listening. 
            # WARNING: Calling GUI methods from non-GUI thread is dangerous.
            # We should emit a signal. But DesktopPet is a QMainWindow.
            # Let's use a hack: set a flag and check it in animate or life_tick? 
            # No, let's do it properly. We need a signal.
            # Since we are in the class, we can't easily add a signal dynamically.
            # We'll rely on `QTimer.singleShot` with 0 delay which pushes to event loop.
            QTimer.singleShot(0, self.start_listening)

        try:
            self.hotkey_listener = keyboard.GlobalHotKeys({
                '<ctrl>+<shift>+l': on_activate
            })
            self.hotkey_listener.start()
            print("Hotkey Listener Started (Ctrl+Shift+L)")
        except Exception as e:
            print(f"Hotkey Error: {e}")

    def open_mic_loop(self):
        """Checks if we should listen, and if so, starts listening."""
        if not self.open_mic_active: return
        if self.audio_thread and self.audio_thread.isRunning():
            # Already listening or processing
            QTimer.singleShot(1000, self.open_mic_loop)
            return
            
        # Only listen if not speaking and not "thinking" (processing)
        if self.current_sprite_name == "idle":
            print("Open Mic: Starting listen cycle...")
            self.start_listening()
        else:
            # Wait and try again
            QTimer.singleShot(2000, self.open_mic_loop)

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        
        # Dynamic Mic Options
        if self.config.get("mic_mode") == "Open Mic (Continuous)":
            if self.open_mic_active:
                action_stop = QAction("🛑 Stop Listening", self)
                action_stop.triggered.connect(self.stop_listening)
                menu.addAction(action_stop)
            else:
                action_start = QAction("🎤 Start Listening", self)
                action_start.triggered.connect(self.start_looping_mic)
                menu.addAction(action_start)
        else:
            action_listen = QAction("🎤 Listen", self)
            action_listen.triggered.connect(self.start_listening)
            menu.addAction(action_listen)
        
        menu.addSeparator()

        action_settings = QAction("⚙️ Settings", self)
        action_settings.triggered.connect(self.open_settings)
        menu.addAction(action_settings)
        
        action_quit = QAction("❌ Close", self)
        action_quit.triggered.connect(self.quit_app)
        menu.addAction(action_quit)
        
        menu.exec(event.globalPos())

    def open_settings(self):
        dialog = SettingsDialog(self, self.config)
        dialog.exec()

    def quit_app(self):
        self.save_state()
        if self.hotkey_listener:
            self.hotkey_listener.stop()
        QApplication.quit()

    def stop_listening(self):
        self.open_mic_active = False
        print("Open Mic: Stopped by user.")
        self.set_sprite("idle")

    def start_looping_mic(self):
        self.open_mic_active = True
        self.open_mic_loop()

    def start_listening(self):
        # Auto-wake if sleeping
        if self.is_sleeping:
            self.wake_up(force=True)

        # If already listening, ignore
        if self.audio_thread and self.audio_thread.isRunning():
            return

        self.set_sprite("thinking") # Look like listening
        # speak("I'm listening...") # removed so Open Mic isn't annoying
        
        self.audio_thread = AudioListener()
        self.audio_thread.transcription_ready.connect(self.handle_listening_result)
        self.audio_thread.error_occurred.connect(self.handle_listening_error)
        self.audio_thread.start()

    def handle_listening_result(self, text):
        print(f"Heard: {text}")
        # Open chat bubble with this text as if user typed it
        self.chat_bubble.show()
        self.chat_bubble.input.setText(text)
        self.chat_bubble.send_message()
        self.set_sprite("idle")
        
        # If Open Mic, loop continues via the timer in open_mic_loop checking status
        if self.open_mic_active:
             QTimer.singleShot(100, self.open_mic_loop)

    def handle_listening_error(self, error_msg):
        # print(error_msg) # Reduce spam for open mic
        self.set_sprite("idle")
        # If Open Mic, keep trying
        if self.open_mic_active:
             QTimer.singleShot(100, self.open_mic_loop)

    def trigger_reminder(self, message):
        self.wake_up(force=True)
        self.chat_bubble.show()
        self.chat_bubble.append_message("ai", f"⏰ REMINDER: {message}")
        speak(f"Reminder: {message}")

    def execute_command(self, token):
        if not pyautogui: return
        
        print(f"Executing Tool: {token}")
        try:
            # Media Controls
            if token == "{{MEDIA_PLAY_PAUSE}}":
                if sys.platform == 'linux':
                    try:
                        subprocess.run(["playerctl", "play-pause"], check=True)
                        print("playerctl: play-pause")
                    except (FileNotFoundError, subprocess.CalledProcessError):
                        if self.keyboard_controller:
                            self.keyboard_controller.tap(keyboard.Key.media_play_pause)
                else:
                    # Windows/Mac (Prefer pynput over pyautogui for media keys)
                    if self.keyboard_controller:
                        self.keyboard_controller.tap(keyboard.Key.media_play_pause)

            elif token == "{{MEDIA_NEXT}}":
                if sys.platform == 'linux':
                    try:
                        subprocess.run(["playerctl", "next"], check=True)
                        print("playerctl: next")
                    except (FileNotFoundError, subprocess.CalledProcessError):
                        if self.keyboard_controller:
                            self.keyboard_controller.tap(keyboard.Key.media_next)
                else:
                    if self.keyboard_controller:
                        self.keyboard_controller.tap(keyboard.Key.media_next)

            elif token == "{{MEDIA_PREV}}":
                if sys.platform == 'linux':
                    try:
                        subprocess.run(["playerctl", "previous"], check=True)
                        print("playerctl: previous")
                    except (FileNotFoundError, subprocess.CalledProcessError):
                        if self.keyboard_controller:
                            self.keyboard_controller.tap(keyboard.Key.media_previous)
                else:
                    if self.keyboard_controller:
                        self.keyboard_controller.tap(keyboard.Key.media_previous)

            elif token == "{{MEDIA_VOL_UP}}":
                if sys.platform == 'linux':
                    try:
                        subprocess.run(["playerctl", "volume", "0.05+"], check=True)
                        print("playerctl: volume up")
                    except (FileNotFoundError, subprocess.CalledProcessError):
                        if self.keyboard_controller:
                            self.keyboard_controller.tap(keyboard.Key.media_volume_up)
                else:
                    if self.keyboard_controller:
                        self.keyboard_controller.tap(keyboard.Key.media_volume_up)

            elif token == "{{MEDIA_VOL_DOWN}}":
                if sys.platform == 'linux':
                    try:
                        subprocess.run(["playerctl", "volume", "0.05-"], check=True)
                        print("playerctl: volume down")
                    except (FileNotFoundError, subprocess.CalledProcessError):
                        if self.keyboard_controller:
                            self.keyboard_controller.tap(keyboard.Key.media_volume_down)
                else:
                    if self.keyboard_controller:
                        self.keyboard_controller.tap(keyboard.Key.media_volume_down)
            
            elif token == "{{GO_TO_SLEEP}}":
                self.enter_sleep()

            # App Controls
            elif token.startswith("{{OPEN_APP:"):
                # Extract app name: {{OPEN_APP: firefox}} -> firefox
                app_name = token.replace("{{OPEN_APP:", "").replace("}}", "").strip().lower()
                # Use Config Map
                cmd = self.config["apps_map"].get(app_name, app_name) 
                print(f"Launching: {cmd}")
                subprocess.Popen(cmd, shell=True)
                
            elif token.startswith("{{CLOSE_APP:"):
                app_name = token.replace("{{CLOSE_APP:", "").replace("}}", "").strip().lower()
                cmd = self.config["apps_map"].get(app_name, app_name)
                print(f"Closing: {cmd}")
                subprocess.run(["pkill", "-f", cmd])

            # Web Search
            elif token.startswith("{{SEARCH:"):
                query = token.replace("{{SEARCH:", "").replace("}}", "").strip()
                print(f"Searching: {query}")
                webbrowser.open(f"https://www.google.com/search?q={query}")
            
            # Weather
            elif token.startswith("{{WEATHER:"):
                location = token.replace("{{WEATHER:", "").replace("}}", "").strip()
                print(f"Checking weather for: {location}")
                try:
                    # format=3 gives "Region: Weather Temp" one liner
                    url = f"https://wttr.in/{location}?format=3"
                    # Ensure valid URL encoding
                    url = url.replace(" ", "+")
                    weather_info = urllib.request.urlopen(url).read().decode('utf-8').strip()
                    
                    self.chat_bubble.show()
                    self.chat_bubble.append_message("ai", f"☁️ {weather_info}")
                    speak(f"Here is the weather: {weather_info}")
                except Exception as e:
                    print(f"Weather Error: {e}")
                    speak("I couldn't check the weather right now.")

            # Reminders
            elif token.startswith("{{REMIND:"):
                # Format: {{REMIND: 60 message...}}
                content = token.replace("{{REMIND:", "").replace("}}", "").strip()
                parts = content.split(" ", 1)
                if len(parts) >= 2:
                    try:
                        seconds = int(parts[0])
                        msg = parts[1]
                        print(f"Setting reminder for {seconds}s: {msg}")
                        # Use QTimer for simple non-blocking wait
                        QTimer.singleShot(seconds * 1000, lambda: self.trigger_reminder(msg))
                    except ValueError:
                        print("Reminder Error: Invalid time format")
                
        except Exception as e:
            print(f"Command Error: {e}")

    def set_sprite(self, name):
        if name in self.sprites and name != self.current_sprite_name:
            self.current_sprite_name = name
            self.label.setPixmap(self.sprites[name])
            self.setMask(self.sprites[name].mask())
            QApplication.processEvents() # Force redraw

    def say(self, text):
        """Speaking wrapper that handles animation"""
        self.set_sprite("speaking")
        speak(text)
        
        # Calculate how long to keep mouth open (approx 10 chars per second? 100ms per char)
        # Minimum 1 second, Max 10 seconds
        duration = max(1000, min(len(text) * 80, 10000))
        QTimer.singleShot(duration, lambda: self.set_sprite("idle"))
        
        # Continuous Conversation
        if self.config.get("continuous_conversation", False):
            # Only listen if not already listening
            if not (self.audio_thread and self.audio_thread.isRunning()):
                QTimer.singleShot(duration + 500, self.start_listening)

    def enter_sleep(self):
        self.is_sleeping = True
        self.is_walking = False
        self.set_sprite("sleeping")
        print("Going to sleep...")
        
        # Deep Sleep: Unload VRAM
        threading.Thread(target=self.unload_vram, daemon=True).start()

    def unload_vram(self):
        try:
            # Force Ollama to unload the model by setting keep_alive to 0
            model = self.config.get("chat_model", "llama3.2")
            data = json.dumps({
                "model": model,
                "keep_alive": 0
            }).encode('utf-8')
            
            # Use standard /api/generate with empty prompt
            req = urllib.request.Request(
                "http://localhost:11434/api/generate", 
                data=data, 
                headers={'Content-Type': 'application/json'}
            )
            with urllib.request.urlopen(req) as response:
                pass # We just wanted to send the signal
                
            print("🧠 Brain (VRAM) Unloaded for Sleep.")
        except Exception as e:
            print(f"VRAM Unload Error: {e}")

    def change_happiness(self, amount):
        self.happiness = max(0, min(100, self.happiness + amount))
        print(f"Happiness: {self.happiness}%")

    def wake_up(self, force=False):
        if not self.is_sleeping: return
        
        if force:
            complaints = [
                "Ugh, five more minutes...", 
                "I was dreaming of electric sheep...", 
                "This better be important.", 
                "Yawn... I'm up, I'm up."
            ]
            speak(random.choice(complaints))
            self.change_happiness(-10)
        else:
            speak("I'm awake!")
            self.change_happiness(20)

        self.is_sleeping = False
        self.is_walking = True
        self.set_sprite("idle")
        print("Waking up!")

    def animate(self):
        if self.is_walking:
            self.x_pos += (2 * self.direction)
            if self.x_pos > 800: self.direction = -1
            if self.x_pos < 100: self.direction = 1
            self.move(self.x_pos, self.y_pos)

    def life_tick(self):
        """Decides what to do based on internal state."""
        if self.chat_bubble.isVisible(): return # Don't interrupt chat
        
        # --- IDLE DETECTION ---
        if pyautogui:
            current_pos = pyautogui.position()
            if current_pos != self.last_mouse_pos:
                self.last_activity_time = time.time()
                self.last_mouse_pos = current_pos
                # Auto-wake on movement
                if self.is_sleeping:
                    self.wake_up()
            
            # Go to sleep if idle > timeout (if enabled)
            timeout_min = self.config.get("idle_timeout", 5)
            if timeout_min > 0 and not self.is_sleeping and (time.time() - self.last_activity_time > (timeout_min * 60)):
                print("User idle detected. Sleeping.")
                self.enter_sleep()
        # ----------------------
        
        # --- SLEEP LOGIC ---
        if self.is_sleeping:        
            # Decay Boredom
            self.boredom += random.randint(1, self.boredom_rate)
        
        # ROLL THE DICE
        roll = random.randint(0, 100)
        
        # 1. Vision Check (Likelihood increases with boredom)
        # Base chance 5%, +1% for every 10 boredom points
        vision_chance = 5 + (self.boredom // 10)
        if roll < vision_chance:
            self.look_at_screen()
            self.boredom = 0 # Reset boredom
            return

        # 2. Spontaneous Thought (Rare: 2% chance)
        if roll > 98:
            self.have_spontaneous_thought()
            self.boredom = 0
            
        # --- EMOTIONAL DECAY ---
        self.happiness = max(0, self.happiness - 1)
        
        # Visual Update based on Mood (if not busy)
        if not self.is_sleeping and self.current_sprite_name in ["idle", "sad", "excited"]:
            if self.happiness > 80:
                self.set_sprite("excited")
            elif self.happiness < 30:
                self.set_sprite("sad")
            else:
                self.set_sprite("idle")

    def look_at_screen(self):
        print("Checking screen...")
        self.set_sprite("thinking") # Visual feedback
        
        vision_model = self.config.get("vision_model", "llama3.2-vision")
        self.vision_thread = VisionBrain(model_name=vision_model)
        self.vision_thread.observation_ready.connect(self.handle_vision_response)
        self.vision_thread.start()

    def handle_vision_response(self, decision, text):
        if decision == "SPEAK":
            print(f"Vision Reacting: {text}")
            self.say(text)
        else:
            print(f"Vision decided to be silent: {text}")
            self.set_sprite("idle")

    def have_spontaneous_thought(self):
        """Generates a random thought or memory."""
        print("Having a spontaneous thought...")
        self.set_sprite("thinking")
        
        def generate_thought():
            try:
                # Try to pull a random memory
                # Since we don't have a "get random" in our simple memory class yet,
                # we'll ask the AI to generate a thought based on general context.
                prompt = "You are a bored desktop pet. Say something random, funny, or ask the user a question about their day. Keep it short."
                response = ollama.chat(model='llama3.2', messages=[{'role': 'user', 'content': prompt}])
                text = response['message']['content']
                # We need to call say() on the main thread. 
                # Since this is a thread, we can't call GUI methods directly safely usually, 
                # but speak() is thread-safe-ish (fire and forget).
                # The sprite change MUST happen on main thread.
                # Best way: emit a signal. But for simplicity in this snippet:
                # We will just assume we can queue it or use QTimer.singleShot from thread (works often in PyQT if main loop active)
                # A cleaner way is to use a Signal.
                # For now, let's rely on the existing 'speak' being thread-safe and ignore the sprite change for the *start* of speech from a background thread?
                # NO, we want the mouth to move.
                # Let's emit a custom signal if we were fully refactoring, but for now:
                # We will run this logic in a QThread properly if we want to be safe.
                pass 
            except Exception as e:
                print(f"Thought Error: {e}")

        # REFACTOR: Use a proper QThread for thought generation to handle signals
        self.thought_thread = AIBrain("Make a random observation", [], MemoryManager()) # Hacky reuse
        # We need a simpler ThoughtThread. Let's just reuse AIBrain structure or make a simple one.
        # Actually, AIBrain takes user_input.
        # Let's just use a dedicated small class or lambda if possible. 
        # But we can't emit to 'say' easily without a slot.
        
        # SIMPLIFICATION: We will just reuse the AIBrain mechanism for thoughts.
        # We'll create a special "system instruction" for AIBrain.
        self.thought_worker = AIBrain("SYSTEM_TRIGGER_BOREDOM", [], self.chat_bubble.memory_manager)
        # We need to teach AIBrain to handle this trigger.
        # OR we just instantiate it with the prompt we want as "user_input" but contextually it's weird.
        
        # Let's just pass the prompt as user input for now, it works.
        prompt = "You are bored. Say something random and short."
        
        pet_name = self.config.get("pet_name", "Digit")
        sys_prompt = self.config.get("system_prompt")
        chat_model = self.config.get("chat_model", "llama3.2")
        
        self.thought_worker = AIBrain(prompt, [], self.chat_bubble.memory_manager, self.system_monitor.get_ai_context_string(), pet_name, sys_prompt, chat_model)
        self.thought_worker.response_ready.connect(self.handle_thought_response)
        self.thought_worker.start()

    def handle_thought_response(self, text):
        self.say(text)


    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.is_walking = False
            self.drag_start_offset = event.globalPosition().toPoint() - self.pos()
            self.click_start_pos = event.globalPosition().toPoint()

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            new_pos = event.globalPosition().toPoint() - self.drag_start_offset
            self.move(new_pos)
            self.x_pos = new_pos.x()
            self.y_pos = new_pos.y()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            release_pos = event.globalPosition().toPoint()
            dist = (release_pos - self.click_start_pos).manhattanLength()
            
            if dist < 5: 
                # Click logic
                bubble_x = self.x()
                bubble_y = self.y() - 250
                self.chat_bubble.move(bubble_x, bubble_y)
                self.chat_bubble.show()
                self.chat_bubble.activateWindow()
            else:
                # Drag logic: Resume walking
                self.is_walking = True

if __name__ == '__main__':
    app = QApplication(sys.argv)
    pet = DesktopPet()
    pet.show()
    sys.exit(app.exec())
