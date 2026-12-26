# Run Digit from its source code

[Back to the front page](../README.md)

On Windows, the [installer](../README.md#%EF%B8%8F-installation) does all of this for you. These steps are for Linux, for changing the code, or for when you'd rather set it up yourself. On a Mac, Digit is untested and has no voice.

## Prerequisites
1.  **Python 3.10 to 3.13.** On Windows, avoid 3.14 for now: PyAudio has no ready-made package for it.
2.  **Ollama:** You need a recent [Ollama](https://ollama.com/) (0.40.25 or newer), installed and running. Then get Digit's AI model, one for both chatting and seeing (1.6 GB):
    ```bash
    ollama pull bonsai-2:4b
    ```
    It needs a graphics chip with about 3 GB of its own memory to be quick. Without one, take `ollama pull qwen3-vl:2b-instruct` (1.9 GB) instead. Any other Ollama model works too, if it can see pictures or you pick a second one for that.
3.  **Linux only:** install these system packages before the Python dependencies (Debian/Ubuntu names):
    ```bash
    sudo apt install build-essential python3-dev python3-venv python3-tk portaudio19-dev libxcb-cursor0 gnome-screenshot
    ```
    Digit does not start without `python3-tk`, and cannot see your screen without `gnome-screenshot`.

## Setup
1.  Clone the repository, or pick **Code > Download ZIP** on GitHub and unpack it:
    ```bash
    git clone https://github.com/NfgOdin/digit.ai.git
    cd digit.ai
    ```
2.  Create a virtual environment (Recommended):
    ```bash
    # Linux/Mac
    python3 -m venv .venv
    source .venv/bin/activate

    # Windows
    python -m venv .venv
    .venv\Scripts\activate
    ```
3.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```

    The next steps fill the folders in `models`. Each has a readme that says what goes in.

4.  Download the voice (about 85 MB). Digit speaks with [Piper](https://github.com/rhasspy/piper) and the `en_US-bryce-medium` voice. Without these files it still runs, but silently. Run this from the `digit.ai` folder.

    **Linux (x86_64):**
    ```bash
    curl -L https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_linux_x86_64.tar.gz | tar xz -C models/voice
    curl -L -o models/voice/en_US-bryce-medium.onnx https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/bryce/medium/en_US-bryce-medium.onnx
    curl -L -o models/voice/en_US-bryce-medium.onnx.json https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/bryce/medium/en_US-bryce-medium.onnx.json
    ```

    **Windows (PowerShell):**
    ```powershell
    curl.exe -L -o piper.zip https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_windows_amd64.zip
    Expand-Archive piper.zip -DestinationPath models/voice
    curl.exe -L -o models/voice/en_US-bryce-medium.onnx https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/bryce/medium/en_US-bryce-medium.onnx
    curl.exe -L -o models/voice/en_US-bryce-medium.onnx.json https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/bryce/medium/en_US-bryce-medium.onnx.json
    ```

    **More voices:** add `en_US-kristin-medium` or `en_US-ljspeech-medium` from [the same place](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US) in the same way, and they show up in **Settings > Audio**.

    **Mac:** the Piper download for Mac is missing libraries it needs, so Digit stays silent there.

    You should end up with:
    ```
    models/voice/
      en_US-bryce-medium.onnx
      en_US-bryce-medium.onnx.json
      piper/
        piper          (piper.exe on Windows)
    ```

5.  Download the speech model (about 148 MB). Digit understands speech with [Whisper](https://github.com/openai/whisper), on your computer. Without it you can still type. Run this from the `digit.ai` folder. It works the same on Linux, Mac and Windows; on Windows, type `curl.exe` instead of `curl`.
    ```bash
    curl -L -o models/speech/model.bin https://huggingface.co/Systran/faster-whisper-base.en/resolve/main/model.bin
    curl -L -o models/speech/config.json https://huggingface.co/Systran/faster-whisper-base.en/resolve/main/config.json
    curl -L -o models/speech/tokenizer.json https://huggingface.co/Systran/faster-whisper-base.en/resolve/main/tokenizer.json
    curl -L -o models/speech/vocabulary.txt https://huggingface.co/Systran/faster-whisper-base.en/resolve/main/vocabulary.txt
    ```

    **For the wake word** (about 6 MB, optional):
    ```bash
    curl -L -o models/wake/encoder.onnx https://huggingface.co/mobilebytesensei/sherpa-onnx-kws-zipformer-gigaspeech-3.3M/resolve/main/encoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx
    curl -L -o models/wake/decoder.onnx https://huggingface.co/mobilebytesensei/sherpa-onnx-kws-zipformer-gigaspeech-3.3M/resolve/main/decoder-epoch-12-avg-2-chunk-16-left-64.onnx
    curl -L -o models/wake/joiner.onnx https://huggingface.co/mobilebytesensei/sherpa-onnx-kws-zipformer-gigaspeech-3.3M/resolve/main/joiner-epoch-12-avg-2-chunk-16-left-64.int8.onnx
    curl -L -o models/wake/tokens.txt https://huggingface.co/mobilebytesensei/sherpa-onnx-kws-zipformer-gigaspeech-3.3M/resolve/main/tokens.txt
    curl -L -o models/wake/bpe.model https://huggingface.co/mobilebytesensei/sherpa-onnx-kws-zipformer-gigaspeech-3.3M/resolve/main/bpe.model
    ```

6.  Download the chess brain (21 MB), [Maia-3](https://github.com/CSSLab/maia3), converted to ONNX. Without it Digit can't play chess. On Windows, type `curl.exe` instead of `curl`.
    ```bash
    curl -L -o models/chess/maia3-5m.fp32.onnx https://huggingface.co/bqrio/maia3-onnx/resolve/main/maia3-5m.fp32.onnx
    ```

The sprites are already included. If you delete them, `python tools/generate_sprite.py` and `python tools/generate_emotions.py` recreate them.

## Start Digit

Run the main script from the `digit.ai` folder. Digit starts Ollama by itself if it isn't running.
```bash
python main.py
```

**The first time, choose the model:** right-click Digit, open **Settings > Models**, pick the model you downloaded for both **Chat Model** and **Vision Model**, and click **Save & Apply**. Otherwise Digit looks for `llama3.2` and `llama3.2-vision`, which are much larger.

**On Windows, you only need that once, or not at all:**
*   **Desktop shortcut:** run `python digit/startup.py` once, or use the button in **Settings > System**. From then on, double-click **Digit**. It opens without a console window.
*   **Start with Windows:** turn on **Start Digit when Windows starts** in **Settings > System**. It is off by default.

If Digit is already running, starting it again opens its chat instead. Started without a console, Digit writes what it does to `data/digit.log`, replaced at each start. The file stays on your computer, and can include parts of your chats.

Your first message needs internet and takes longer, because Digit downloads a small model (about 80 MB) for its long-term memory and some language data for its voice.

## Updating
Your settings, chats and memories are in `data`, and an update doesn't touch them. Close Digit first.

*   **Cloned with Git:** run `git pull` in the `digit.ai` folder, then `pip install -r requirements.txt` in Digit's virtual environment.
*   **Downloaded as a ZIP:** unpack the new ZIP into a new folder, copy `data`, `models` and your own characters over from the old one, then do steps 2 and 3 again.

## Build the installer

`installer/build.py` packs `Digit-Setup.exe`. How it works is under "Windows installer" in [GEMINI.md](../GEMINI.md).
