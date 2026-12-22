"""Cross-platform episode commands. All outputs live in the user's episode directory."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import math
import shutil
import subprocess
import sys

SKILL = Path(__file__).resolve().parent.parent
BLENDER = os.getenv("BLENDER", "blender")


def scaffold(root):
    if root.exists():
        raise SystemExit(f"Choose a new directory. Already exists: {root}")
    shutil.copytree(SKILL / "examples/trench", root, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (root / "blender/lib_trench.py").rename(root / "blender/lib_world.py")
    film = root / "blender/film.py"
    film.write_text(film.read_text(encoding="utf-8").replace("import lib_trench as T", "import lib_world as T"), encoding="utf-8")
    for name in ["voice/tts.py", "audio/mix.py", "audio/finish.py"]:
        shutil.copy2(SKILL / "scripts" / Path(name).name, root / name)
    for name in ["chars/out", "fx/out", "voice/segs", "renders/film", "stills/film"]:
        (root / name).mkdir(parents=True, exist_ok=True)
    print(f"Created {root}. Replace the example script, shots, assets and score together.")


def draft(root):
    """Estimated beat positions for offline blocking. Never replace recorded word timings."""
    target = root / "voice/words.json"
    if target.exists() and not json.loads(target.read_text(encoding="utf-8")).get("draft"):
        raise SystemExit("Real timings already exist. Use a fresh episode for rough blocking.")
    script = json.loads((root / "voice/script.json").read_text(encoding="utf-8"))
    t, segments = 0.4, []
    for seg in script["segments"]:
        words, start = [], t
        for token in seg["text"].split():
            words.append(dict(w=token.strip('.,!?:"'), s=round(t, 3), e=round(t + .28, 3)))
            t += .31
        if not words:
            raise SystemExit(f"Empty segment: {seg['id']}")
        segments.append(dict(id=seg["id"], text=seg["text"], t0=start, end=t, words=words))
        t += seg["gap"]
    target.write_text(json.dumps(dict(draft=True, total=round(t+1.2, 3), segments=segments), indent=2), encoding="utf-8")
    print("Estimated timings for stills only. Generate narration before final rendering.")


def run(*cmd):
    subprocess.run(cmd, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["doctor", "new", "assets", "draft", "board", "voice", "stills", "render", "finish"])
    parser.add_argument("folder", nargs="?", type=Path)
    parser.add_argument("--frames", help="Comma-separated positive frame numbers for stills")
    parser.add_argument("--scale", type=float, default=.4, help="Preview resolution fraction")
    args = parser.parse_args()
    cmd = args.command
    if cmd == "doctor":
        for tool in [BLENDER, "ffmpeg", "ffprobe"]:
            print(tool, shutil.which(tool) or "missing")
        for module in ["PIL", "numpy", "edge_tts"]:
            print(module, "available" if importlib.util.find_spec(module) else "missing")
        return
    if not args.folder:
        parser.error("specify an episode directory")
    root = args.folder.expanduser().resolve()
    if cmd == "new":
        return scaffold(root)
    if not (root / "blender/lib_world.py").is_file():
        parser.error("use 'new' to create an episode first")
    if cmd == "draft":
        return draft(root)
    if cmd == "assets":
        for part in ["chars", "fx"]:
            run(sys.executable, root / part / f"draw_{part}.py", root / part / "out")
        return
    if cmd == "voice":
        return run(sys.executable, root / "voice/tts.py", root)
    timing = root / "voice/words.json"
    if not timing.is_file():
        parser.error("run draft or voice first")
    if cmd == "board":
        return run(sys.executable, SKILL / "scripts/board.py", root)
    blender = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P", root / "blender/film.py", "--"]
    words = json.loads(timing.read_text(encoding="utf-8"))
    script = json.loads((root / "voice/script.json").read_text(encoding="utf-8"))
    def lines(data):
        return [(s["id"], s["text"]) for s in data["segments"]]
    if lines(words) != lines(script):
        parser.error("script changed, regenerate timings first")
    if cmd == "stills":
        if not 0 < args.scale <= 1 or int(100 * args.scale) == 0:
            parser.error("scale must be between 0.01 and 1")
        if args.frames and not re.fullmatch(r"[1-9]\d*(,[1-9]\d*)*", args.frames):
            parser.error("expected frame numbers like 1,90")
        return run(*blender, "--stills", str(args.scale), *(["--frames", args.frames] if args.frames else []))
    if words.get("draft") or not (root / "voice/voice_raw.wav").is_file():
        parser.error("final export requires recorded audio and real word timings")
    out = root / (root.name + ".mp4")
    if out.exists():
        parser.error(f"move the previous export before writing {out}")
    if cmd == "render":
        if any((root / "renders/film").glob("f_*.png")):
            parser.error("archive previous frames before rendering, or use finish to reuse them")
        run(*blender, "--anim", "1.0")
    cues = json.loads((root / "renders/cues.json").read_text(encoding="utf-8"))
    if cues["frames"] != math.ceil(words["total"] * 30) or timing.stat().st_mtime > (root / "renders/cues.json").stat().st_mtime:
        parser.error("timings have changed since the last render")
    frames = sorted((root / "renders/film").glob("f_*.png"))
    if frames and timing.stat().st_mtime > min(p.stat().st_mtime for p in frames):
        parser.error("frames predate the current timings")
    if not frames or [p.name for p in frames] != [f"f_{n:04}.png" for n in range(1, cues["frames"]+1)]:
        parser.error("missing, stale or incomplete frame sequence")
    for name in ["music", "mix"]:
        run(sys.executable, root / f"audio/{name}.py", root)
    run(sys.executable, root / "audio/finish.py", root, out)


if __name__ == "__main__":
    main()
