# Digit.ai 🤖
> *Your Sentient AI Desktop Companion*

Digit is a "living" desktop pet that sees your screen, hears your voice, manages your system, and has its own personality. Powered by local LLMs (Ollama), it respects your privacy while acting as a helpful, sassy, or cute assistant.

![Digit Idle](sprites/idle.png)

## ✨ Features

### 🧠 Sentience & Personality
*   **Mood System:** Digit gets happy when you talk to it and lonely if ignored. It has visual states for Idle, Happy, Sad, Thinking, Sleeping, and Speaking.
*   **Biological Rhythms:** It has an **Energy** bar. It gets tired during the day and needs to sleep. It recharges while you are away (Offline Recharge).
*   **Boredom:** If you ignore it, it might check what you're doing or say something random.

### 👁️ Senses
*   **Vision:** Sees your screen (via Llama 3.2 Vision) and comments on games, code, or videos.
*   **Hearing:** Supports "Open Mic" continuous conversation or Push-to-Talk.
*   **System Awareness:** Knows your CPU usage, RAM, GPU temps, and Battery. "Why is the CPU so hot?"

### ⚡ Agency
*   **App Control:** "Open Firefox", "Close Discord".
*   **Media Control:** "Pause music", "Next song".
*   **Web Search:** "Search for Linux tutorials".
*   **Reminders:** "Remind me to stretch in 10 minutes."

### 📊 Utility
*   **Stat Tracking:** Logs system performance (CPU/GPU/Temps) to a CSV file for analysis.
*   **Resource Efficient:** When Digit sleeps, it unloads the AI model from VRAM to free up resources for your gaming.

## 🛠️ Installation

### Prerequisites
1.  **Python 3.10+**
2.  **Ollama:** You need [Ollama](https://ollama.com/) installed and running.
    ```bash
    ollama pull llama3
    ollama pull llama3.2-vision
    ```

### Setup
1.  Clone the repository:
    ```bash
    git clone https://github.com/yourusername/digit.ai.git
    cd digit.ai
    ```
2.  Create a virtual environment (Recommended):
    ```bash
    python -m venv .venv
    source .venv/bin/activate  # Linux/Mac
    # .venv\Scripts\activate   # Windows
    ```
3.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```
    *Note: On Linux, you might need system headers for Audio:*
    `sudo apt install python3-pyaudio portaudio19-dev`

4.  Generate Sprites (First run only):
    ```bash
    python generate_sprite.py
    python generate_emotions.py
    ```

## 🚀 Usage

Run the main script:
```bash
python main.py
```

### Controls
*   **Left Click + Drag:** Move Digit around.
*   **Right Click:** Open Menu (Listen, Settings, Close).
*   **Ctrl + Shift + L:** Quick Listen (Hotkey).
*   **Click:** Wake up / Open Chat.

## 🔧 Configuration

Right-click Digit and select **Settings** to:
*   Enable **Open Mic** (Hands-free mode).
*   Enable **Continuous Conversation**.
*   Edit **Trusted Apps** (Map voice commands to system programs).
*   Enable **System Logging** (CSV).
*   Adjust **Idle Timeout** (Auto-sleep).

## 🏗️ Architecture

See [GEMINI.md](GEMINI.md) for a deep dive into the "Consciousness Loop" and technical design.

---
*Powered by PyQt6, Ollama, and Coffee. ☕*
