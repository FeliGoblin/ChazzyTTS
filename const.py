from enum import Enum, StrEnum, IntEnum
from dotenv import load_dotenv
import os

load_dotenv("settings.env")

ON = True
OFF = False


class Const(StrEnum):
    API_KEY = str(os.getenv("API_KEY"))
    API_REGION = str(os.getenv("API_REGION"))
    MAIN_CHANNEL = str(os.getenv("MAIN_CHANNEL"))
    TTS_RATE = str(os.getenv("TTS_RATE"))
    TTS_PITCH = str(os.getenv("TTS_PITCH"))
    TTS_FILE = "output.wav"
    LABEL = "label"
    WIDTH = "width"
    REPEAT = "repeat"
    _ = "_"


class Layout(IntEnum):
    FIXED_WIDTH = 450
    FIXED_ROW_HEIGHT = 30
    DEFAULT_ROWS = 2


class Emotion(StrEnum):
    DEFAULT = "Default"
    EMPATHETIC = "Empathetic"
    EXCITED = "Excited"
    RELIEVED = "Relieved"
    SHY = "Shy"


class Voice(StrEnum):
    EN_DEREK = "en-US-DerekMultilingualNeural"

FIXES = {
    "n;t": "n't",
}

PRONUNCIATIONS = {
}
