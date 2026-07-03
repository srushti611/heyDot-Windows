import mss
from PIL import Image
import pyttsx3
import customtkinter as ctk
import threading
import time
import os
import io
import requests  # Added for cloud API requests
import speech_recognition as sr
import keyboard

# --- INITIALIZATION ---
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# Your Live Render Production Endpoint URL
API_URL = "https://heydot-backend.onrender.com/analyze"

class HeyDotClientApp:
    def __init__(self):
        self.tts_engine = pyttsx3.init('sapi5')
        self.tts_engine.setProperty('rate', 185)
        
        self.recognizer = sr.Recognizer()
        
        # Setup Lightweight GUI Overlay
        self.root = ctk.CTk()
        self.root.title("heyDot")
        self.root.geometry("450x220+40+40")
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.95)
        
        self.status_label = ctk.CTkLabel(self.root, text="System Ready (Alt + D)", font=("Segoe UI", 16, "bold"))
        self.status_label.pack(pady=20)
        
        self.response_textbox = ctk.CTkTextbox(self.root, width=420, height=110, font=("Segoe UI", 12))
        self.response_textbox.pack(pady=10)
        self.response_textbox.insert("0.0", "Press Alt + D to analyze screen context live...")
        
        self.is_processing = False
        
        # Bind the global hotkey
        keyboard.add_hotkey('alt+d', self.trigger_assistant)

    def speak(self, text):
        self.tts_engine.say(text)
        self.tts_engine.runAndWait()

    def update_ui(self, status, response_text):
        self.status_label.configure(text=status)
        self.response_textbox.delete("0.0", "end")
        self.response_textbox.insert("0.0", response_text)

    def trigger_assistant(self):
        if not self.is_processing:
            self.is_processing = True
            threading.Thread(target=self.process_voice_and_screen, daemon=True).start()

    def process_voice_and_screen(self):
        self.update_ui("📸 Context Captured!", "Uploading screen context...")
        
        image_path = "live_shot.png"
        audio_path = "live_voice.wav"
        
        # 1. Capture Desktop Screen Frame
        with mss.mss() as sct:
            monitor = sct.monitors[1]
            screenshot = sct.grab(monitor)
            img = Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")
            img.save(image_path)

        # 2. Capture Voice Input via Microphone
        self.update_ui("🎤 Listening to command...", "Ask your question now...")
        try:
            with sr.Microphone() as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=0.4)
                audio = self.recognizer.listen(source, timeout=4, phrase_time_limit=5)
            
            # Save raw audio bytes as a temporary wave file format to send
            with open(audio_path, "wb") as f:
                f.write(audio.get_wav_data())
                
            self.update_ui("🌐 Streaming to Live Cloud Engine...", "Running cloud model inference...")
            
            # 3. Package and stream files across the connection payload
            with open(image_path, "rb") as img_file, open(audio_path, "rb") as aud_file:
                files = {
                    "screenshot": ("screenshot.jpg", img_file, "image/jpeg"),
                    "audio": ("audio.wav", aud_file, "audio/wav")
                }
                
                # Make HTTP POST request to Render
                response = requests.post(API_URL, files=files, timeout=30)
                
            if response.status_code == 200:
                data = response.json()
                ai_response = data.get("response", "No response content received.")
                transcription = data.get("transcription", "Unknown speech.")
                
                print(f"Cloud Transcribed Command: {transcription}")
                self.update_ui("✅ Assistant Response", ai_response)
                self.speak(ai_response)
            else:
                raise Exception(f"Server Error Code: {response.status_code}\nDetail: {response.text}")
                
        except Exception as e:
            self.update_ui("❌ Error Occurred", str(e))
            
        finally:
            # Clean up client file system garbage cache blocks
            if os.path.exists(image_path):
                os.remove(image_path)
            if os.path.exists(audio_path):
                os.remove(audio_path)
            
        time.sleep(2)
        self.update_ui("System Ready (Alt + D)", "Waiting for activation...")
        self.is_processing = False

if __name__ == "__main__":
    app = HeyDotClientApp()
    app.root.mainloop()