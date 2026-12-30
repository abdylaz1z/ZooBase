"""Generate the scene voice tracks using Piper and a locally supplied Denis model."""
import argparse
import json
import wave
from pathlib import Path
from piper_tts import PiperVoice

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--model", required=True)
args = parser.parse_args()
voice = PiperVoice.load(args.model)
for i, scene in enumerate(json.loads((root / "scenes.json").read_text())):
    with wave.open(str(root / "voice" / f"{i:02}.wav"), "wb") as output:
        voice.synthesize_wav(scene["voice"], output)
