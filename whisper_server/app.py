import os
import subprocess
import tempfile
import requests
import whisper
import sounddevice as sd
import soundfile as sf
import numpy as np
import pyttsx3
from flask import Flask, jsonify

app = Flask(__name__)

# Load whisper model (base model is relatively small and fast)
print("Loading Whisper model...")
model = whisper.load_model("base")
print("Whisper model loaded.")

# Initialize TTS engine
tts_engine = pyttsx3.init()
tts_engine.setProperty('rate', 150)  # speaking rate (words per minute)
print("TTS engine initialized.")

GEMMA_URL = os.getenv("GEMMA_URL", "http://localhost:14159/ask")

def speak_text(text):
    """Speak the given text aloud using pyttsx3."""
    try:
        print(f"[TTS] Speaking: {text[:80]}...")
        tts_engine.say(text)
        tts_engine.runAndWait()
    except Exception as e:
        print(f"[TTS] Error speaking text: {e}")

def play_beep():
    try:
        wav_path = os.path.join(os.path.dirname(__file__), 'response.wav')
        data, fs = sf.read(wav_path)
        sd.play(data, fs)
        sd.wait()
    except Exception as e:
        print(f"Error playing response.wav: {e}")

ALSA_DEVICE = "plughw:0,0"

def record_audio(fs=16000, duration=5):
    print("Recording audio...")
    try:
        with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
            tmp_path = tmp.name
        subprocess.run(
            ["arecord", "-D", ALSA_DEVICE, "-f", "S16_LE", "-r", str(fs),
             "-c", "1", "-d", str(duration), tmp_path],
            check=True, capture_output=True
        )
        print("Recording finished.")
        data, _ = sf.read(tmp_path, dtype='float32')
        os.unlink(tmp_path)
        return data
    except Exception as e:
        print(f"Error recording audio: {e}")
        return None

@app.route('/wake', methods=['POST'])
def wake():
    print("Wake word detected! Waking up...")
    
    # 1. Play beep
    play_beep()
    
    # 2. Record audio
    fs = 16000
    audio_data = record_audio(fs=fs, duration=5)
    
    if audio_data is None:
        return jsonify({"error": "Failed to record audio"}), 500

    # 3. Transcribe audio
    print("Transcribing...")
    result = model.transcribe(audio_data, fp16=False)
    text = result['text'].strip()
    print(f"Transcribed Text: {text}")

    # Log text to file
    log_dir = os.path.join(os.path.dirname(__file__), 'log')
    os.makedirs(log_dir, exist_ok=True)
    with open(os.path.join(log_dir, 'whisper.log'), 'a') as f:
        f.write(f"{text}\n")

    if not text:
        return jsonify({"error": "No speech detected"}), 400

    QUERY_SERVER_URL = os.getenv("QUERY_SERVER_URL", "http://localhost:5000/search")
    
    # 4. Routing Logic
    prefix = "could you please"
    if text.lower().startswith(prefix):
        # Send to Gemma 4
        try:
            print(f"Sending prompt to Gemma at {GEMMA_URL}...")
            response = requests.post(GEMMA_URL, json={"prompt": text}, timeout=60)
            response.raise_for_status()
            resp_json = response.json()
            gemma_answer = resp_json.get("response", "")
            should_speak = resp_json.get("speak", False)
            print(f"Gemma Answer: {gemma_answer}")
            if should_speak and gemma_answer:
                speak_text(gemma_answer)
            return jsonify({"transcription": text, "routing": "gemma", "reply": gemma_answer})
        except Exception as e:
            print(f"Error interacting with Gemma bot: {e}")
            return jsonify({"transcription": text, "error": str(e)}), 500
    else:
        # Send to Query Server
        try:
            print(f"Sending query directly to Query Server at {QUERY_SERVER_URL}...")
            response = requests.post(QUERY_SERVER_URL, json={"query": text}, timeout=30)
            response.raise_for_status()
            search_result = response.json().get("result", "")
            print(f"Search Result: {search_result}")
            return jsonify({"transcription": text, "routing": "query_server", "reply": search_result})
        except Exception as e:
            print(f"Error interacting with Query Server: {e}")
            return jsonify({"transcription": text, "error": str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001)
