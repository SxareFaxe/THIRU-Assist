 # D:\thiru_assistant\backend\app.py
from flask import Flask, render_template
from flask_socketio import SocketIO, emit
# Remove this: import pyaudio # You are using pvrecorder, pyaudio is not directly used here
import numpy as np
import pvporcupine
import pvrecorder
import pvcobra # Added for VAD (Voice Activity Detection)
# Add this: import pvcobra # You don't have cobra in your app.py but it's in requirements.txt. Recommended for VAD.
import whisper
import os
from gtts import gTTS
import io
import base64
import time
import threading
import collections # You used collections.deque in my last full example, good to import

# Define base directory (already doing this, keep it)
basedir = os.path.abspath(os.path.dirname(__file__))

# --- Diagnostics for Flask paths (keep these for now) ---
print(f"DEBUG: basedir (app.py location): {basedir}")
flask_static_path = os.path.join(basedir, '..', 'frontend')
flask_template_path = os.path.join(basedir, '..', 'frontend')
print(f"DEBUG: Flask static_folder set to: {flask_static_path}")
print(f"DEBUG: Flask template_folder set to: {flask_template_path}")


app = Flask(__name__,
            static_folder=flask_static_path,
            template_folder=flask_template_path) # Changed to use variables

# Custom modules
from config import PICOVOICE_ACCESS_KEY, HOTWORD_MODEL_PATH, WHISPER_MODEL_SIZE, WHISPER_LANGUAGE, THIRUKKURAL_DATA_PATH
from nlu_processor import ThirukkuralNLU

app.config['SECRET_KEY'] = 'your_secret_key_here'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')

# --- Global Variables for Assistant State ---
# Use global variables from my last full code for consistency, your current ones are slightly different
porcupine_instance = None # Renamed from 'porcupine' for clarity
recorder_instance = None # Renamed from 'recorder'
cobra_instance = None # Added for VAD, if you plan to use it

whisper_model = None
nlu_processor = None
is_listening_for_hotword = True # Start in hotword mode
is_listening_for_command = False
voice_activity_frames_count = 0
silence_frames_threshold = 20 # Number of silent frames to detect end of command (adjust as needed)
command_audio_buffer = collections.deque() # Use deque for efficient appending/popping


# --- Constants ---
SAMPLE_RATE = 16000
# Removed CHANNELS, PVRecorder handles it.
# CHUNK_SIZE = 512 # This was problematic, use Porcupine's frame_length
PV_FRAME_LENGTH = 512 # Picovoice's required frame length for processing
RECORDER_CHUNK_SIZE = PV_FRAME_LENGTH # Ensure recorder uses PV's frame length


# --- Initialize Models ---
def initialize_models():
    global porcupine_instance, recorder_instance, cobra_instance, whisper_model, nlu_processor

    print("Initializing Porcupine hotword detector...")
    # --- Diagnostics for Hotword path ---
    print(f"DEBUG: HOTWORD_MODEL_PATH from config.py: {HOTWORD_MODEL_PATH}")
    if not os.path.exists(HOTWORD_MODEL_PATH):
        print(f"DEBUG: Hotword model file DOES NOT EXIST at: {HOTWORD_MODEL_PATH}")
    else:
        print(f"DEBUG: Hotword model file EXISTS at: {HOTWORD_MODEL_PATH}")

    try:
        porcupine_instance = pvporcupine.create(
            access_key=PICOVOICE_ACCESS_KEY,
            keyword_paths=[HOTWORD_MODEL_PATH], # <-- USE THE VARIABLE HERE!
            sensitivities=[0.6]
        )
        print("Porcupine initialized.")
    except Exception as e:
        print(f"Error initializing Porcupine: {e}")
        porcupine_instance = None

    # --- Initialize Picovoice Cobra (Voice Activity Detector) ---
    print("Initializing Cobra VAD...")
    try:
        cobra_instance = pvcobra.create(access_key=PICOVOICE_ACCESS_KEY)
        print("Cobra VAD initialized.")
    except Exception as e:
        print(f"Error initializing Cobra VAD: {e}. Check AccessKey.")
        cobra_instance = None


    print("Initializing PVRecorder...")
    try:
        recorder_instance = pvrecorder.PvRecorder( # Renamed variable
            frame_length=porcupine_instance.frame_length if porcupine_instance else RECORDER_CHUNK_SIZE, # Use porcupine_instance
            device_index=-1
        )
        print("PVRecorder initialized.")
    except Exception as e:
        print(f"Error initializing PVRecorder: {e}")
        recorder_instance = None


    print(f"Loading Whisper model ({WHISPER_MODEL_SIZE})... This might take a while.")
    try:
        whisper_model = whisper.load_model(WHISPER_MODEL_SIZE)
        print("Whisper model loaded.")
    except Exception as e:
        print(f"Error loading Whisper model: {e}")
        whisper_model = None

    print("Initializing Thirukkural NLU processor...")
    nlu_processor = ThirukkuralNLU(THIRUKKURAL_DATA_PATH)
    print("NLU processor initialized.")

    if not all([porcupine_instance, recorder_instance, cobra_instance, whisper_model, nlu_processor]): # Check cobra too
        print("Warning: One or more core components failed to initialize. Assistant may not function correctly.")
        socketio.emit('assistant_status', {'status': 'error', 'message': 'Initialization failed. Check server logs.'})
    else:
        socketio.emit('assistant_status', {'status': 'ready', 'message': 'Assistant ready. Say "Hey Thirukkural!"'})


# --- Audio Processing Thread (Modified to use Cobra and deque) ---
def audio_processing_thread():
    global is_listening_for_hotword, is_listening_for_command
    global voice_activity_frames_count, command_audio_buffer

    if not all([porcupine_instance, recorder_instance, cobra_instance, whisper_model, nlu_processor]):
        print("Audio thread cannot start: missing initialized components.")
        return

    try:
        recorder_instance.start()
        print("PVRecorder started recording.")
        socketio.emit('assistant_status', {'status': 'ready', 'message': 'Assistant ready. Say "Hey Thirukkural!"'})
    except Exception as e:
        print(f"Failed to start pvrecorder: {e}")
        socketio.emit('assistant_status', {'status': 'error', 'message': 'Microphone error. Cannot start.'})
        return

    while True:
        try:
            pcm = recorder_instance.read() # Reads RECORDER_CHUNK_SIZE (512) frames
            pcm_np = np.frombuffer(pcm, dtype=np.int16) # Convert to numpy array

            if is_listening_for_hotword:
                hotword_idx = porcupine_instance.process(pcm)
                if hotword_idx >= 0:
                    print(f"Hotword detected: {porcupine_instance.keywords[hotword_idx].keyword_label}")
                    is_listening_for_hotword = False
                    is_listening_for_command = True
                    voice_activity_frames_count = 0
                    command_audio_buffer.clear()
                    socketio.emit('assistant_status', {'status': 'listening', 'message': 'Listening for command...'})

            elif is_listening_for_command:
                command_audio_buffer.extend(pcm_np)
                voice_probability = cobra_instance.process(pcm)

                if voice_probability > 0.6:
                    voice_activity_frames_count = 0
                else:
                    voice_activity_frames_count += 1
                    if voice_activity_frames_count >= silence_frames_threshold:
                        print("Silence detected, processing command...")
                        is_listening_for_command = False
                        is_listening_for_hotword = True

                        socketio.emit('assistant_status', {'status': 'processing', 'message': 'Processing your request...'})
                        process_command(np.array(command_audio_buffer, dtype=np.int16))
                        command_audio_buffer.clear()
                        socketio.emit('assistant_status', {'status': 'ready', 'message': 'Assistant ready. Say "Hey Thirukkural!"'})

            time.sleep(0.01) # Small sleep, though pvrecorder.read() is blocking

        except Exception as e:
            print(f"Error in audio processing loop: {e}")
            is_listening_for_command = False
            is_listening_for_hotword = True
            socketio.emit('assistant_status', {'status': 'error', 'message': 'Audio processing error. Restarting listener.'})
            command_audio_buffer.clear()
            time.sleep(1)

def process_command(audio_data):
    global whisper_model, nlu_processor

    if whisper_model is None:
        print("Whisper model not loaded. Cannot process command.")
        socketio.emit('response', {'text_tamil': "உதவியாளர் தயார் இல்லை. விஸ்பர் மாடல் ஏற்றப்படவில்லை.", 'text_english': "Assistant not ready. Whisper model not loaded."})
        return

    try:
        # Convert audio_data (int16 numpy array) to float32 for Whisper
        audio_data_float32 = audio_data.astype(np.float32) / 32768.0

        print(f"Transcribing {len(audio_data_float32)/SAMPLE_RATE:.2f} seconds of audio...")
        result = whisper_model.transcribe(audio_data_float32, language=WHISPER_LANGUAGE)
        user_query_tamil = result["text"]
        print(f"User Query (Tamil): {user_query_tamil}")
        socketio.emit('user_query', {'text_tamil': user_query_tamil})

        # NLU Processing
        nlu_response = nlu_processor.process_query(user_query_tamil)

        response_tamil = nlu_response.get("response_tamil", "")
        response_english = nlu_response.get("response_english", "")

        print(f"Assistant Response (Tamil): {response_tamil}")
        print(f"Assistant Response (English): {response_english}")

        socketio.emit('response', {'text_tamil': response_tamil, 'text_english': response_english})

        # Text-to-Speech (English)
        if response_english:
            try:
                tts_english = gTTS(text=response_english, lang='en', slow=False)
                english_audio_io = io.BytesIO()
                tts_english.write_to_fp(english_audio_io)
                english_audio_io.seek(0)
                encoded_english_audio = base64.b64encode(english_audio_io.read()).decode('utf-8')
                socketio.emit('play_audio_english', {'audio_data': encoded_english_audio})
            except Exception as tts_e:
                print(f"Error generating English TTS: {tts_e}")
                socketio.emit('response', {'text_english': "Error generating English audio."})


        # Text-to-Speech (Tamil)
        if response_tamil:
            try:
                tts_tamil = gTTS(text=response_tamil, lang='ta', slow=False)
                tamil_audio_io = io.BytesIO()
                tts_tamil.write_to_fp(tamil_audio_io)
                tamil_audio_io.seek(0)
                encoded_tamil_audio = base64.b64encode(tamil_audio_io.read()).decode('utf-8')
                socketio.emit('play_audio_tamil', {'audio_data': encoded_tamil_audio})
            except Exception as tts_e:
                print(f"Error generating Tamil TTS: {tts_e}")
                socketio.emit('response', {'text_tamil': "தமிழ் ஆடியோ உருவாக்குவதில் பிழை."})

    except Exception as e:
        print(f"Error processing command: {e}")
        socketio.emit('response', {'text_tamil': "கோரிக்கையை செயலாக்குவதில் சிக்கல் ஏற்பட்டது.", 'text_english': "An error occurred while processing your request."})
    finally:
        pass # Status is handled by audio_processing_thread when it goes back to hotword listening


# --- Flask Routes and SocketIO Events ---
@app.route("/")
def index():
    try:
        print("Rendering index.html...")
        return render_template("index.html")
    except Exception as e:
        print(f"🔥 Caught server error: {e}")
        return "Something went wrong!", 500

@socketio.on('connect')
def test_connect():
    print('Client connected')
    emit('assistant_status', {'status': 'initializing', 'message': 'Initializing models... Please wait.'})
    # The audio processing thread will handle updating status once initialized and ready

@socketio.on('disconnect')
def test_disconnect():
    print('Client disconnected')

if __name__ == '__main__':
    initialize_models()
    print("Starting audio processing thread...")
    audio_thread = threading.Thread(target=audio_processing_thread)
    audio_thread.daemon = True
    audio_thread.start()
    time.sleep(5)
    socketio.run(app, debug=True, allow_unsafe_werkzeug=True, port=5000)