from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.core import env
from analysis_engine import whisper

print("Loading Faster-Whisper", env("WHISPER_MODEL", "tiny"))
whisper()
if env("SEMANTICS", "1") == "1":
    from semantics import model

    print("Loading MiniLM")
    model()
print("Local models ready")
