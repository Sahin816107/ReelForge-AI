"""Author the four local, narrated photo essays. Requires FFmpeg with libflite."""

import subprocess as sp
from pathlib import Path
import tempfile
import os

ROOT = Path(__file__).resolve().parents[1]
stories = [
    [
        "Why do the best interviews sound like conversations? It starts with a little silence.",
        "Put down your list of questions and listen for the moment your guest lights up.",
        "Ask them to take you back to the beginning. What did that room feel like?",
        "Wait for the details. Sometimes the best story begins just after the first answer.",
    ],
    [
        "How do you capture the scale of a mountain in one photograph? Start with a person.",
        "An orange jacket gives the eye a place to land against all that blue.",
        "Step back, and let the trail lead the viewer from the foreground to the distant peaks.",
        "Wait until the first light catches the ridge. Now the landscape tells a story.",
    ],
    [
        "What gets you out of bed for an early morning run? For me it starts the night before.",
        "I put my shoes by the door and decide on a route that takes just ten minutes.",
        "The first few steps are always the hardest. I start slowly enough to hold a conversation.",
        "Once the sun is up, I can decide if I want to keep going. Most mornings I do.",
    ],
    [
        "What makes a crowd move together? A good dance track is a conversation with the room.",
        "Listen to the drums. A simple kick gives everyone the same point of reference.",
        "Take away the bass for a few bars. Now the room is waiting for the next beat.",
        "Bring it back on the first beat of the chorus and listen to the crowd.",
    ],
]


def run(*args):
    sp.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


for i, lines in enumerate(stories):
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        for j, line in enumerate(lines):
            Path("voice.txt").write_text(line)
            run(
                "-f",
                "lavfi",
                "-i",
                "flite=textfile=voice.txt:voice=slt"
                if i == 2
                else "flite=textfile=voice.txt:voice=awb"
                if i == 1
                else "flite=textfile=voice.txt:voice=rms",
                "-af",
                "adelay=280,apad=pad_dur=0.7",
                "a.wav",
            )
            # Each chapter has its own slide and framing, with no embedded captions.
            w = [828, 722, 600, 806][j]
            run(
                "-loop",
                "1",
                "-framerate",
                "24",
                "-i",
                ROOT / f"frontend/public/{i}.jpg",
                "-i",
                "a.wav",
                "-vf",
                f"crop={w}:{w * 9 // 32 * 2},scale=960:540,format=yuv420p",
                "-shortest",
                "-c:a",
                "aac",
                "-ar",
                "44100",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                f"{j}.mp4",
            )
        Path("list").write_text("".join(f"file {j}.mp4\n" for j in range(4)))
        run(
            "-f",
            "concat",
            "-i",
            "list",
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            ROOT / f"backend/samples/{i}.mp4",
        )
        os.chdir(ROOT)
