# config.py
import os
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
PICOVOICE_ACCESS_KEY = "prparh+xO+CpvonIHcAYHKkC/MOwxXXx+vm/Okrv2603c3U3ZlLKOw==" # Get this from Picovoice Console
HOTWORD_MODEL_PATH = os.path.join(BASE_DIR,"models","hotword","hey_thirukkural.ppn") # Path to your .ppn file
WHISPER_MODEL_SIZE = "small" # or "base", "medium", "large" for Whisper
WHISPER_LANGUAGE = "ta" # Tamil

# Path to your structured Thirukkural data
THIRUKKURAL_DATA_PATH = os.path.join(BASE_DIR, "thirukkural_data.json")