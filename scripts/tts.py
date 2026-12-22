"""edge-tts per segment with word boundaries -> voice/segs/segNN.mp3 + words.json (absolute times after concat)."""
import asyncio, json, os, subprocess, sys
import edge_tts
root = sys.argv[1]
cfg = json.load(open(f"{root}/voice/script.json", encoding="utf-8"))
out = f"{root}/voice/segs"; os.makedirs(out, exist_ok=True)

async def one(i, seg):
    for attempt in range(3):
        try:
            c = edge_tts.Communicate(seg["text"], cfg["voice"], rate=seg["rate"], pitch=seg["pitch"], boundary="WordBoundary")
            words, buf = [], bytearray()
            async for ch in c.stream():
                if ch["type"] == "audio": buf += ch["data"]
                elif ch["type"] == "WordBoundary":
                    words.append({"w": ch["text"], "s": ch["offset"] / 1e7, "d": ch["duration"] / 1e7})
            if not buf or not words: raise RuntimeError("missing audio or word timings")
            open(f"{out}/seg{i:02d}.mp3", "wb").write(buf)
            return words
        except Exception as e:
            if attempt == 2:
                raise SystemExit(f"Segment {i} failed: {e}") from e
            print("retry", i, e, flush=True)
            await asyncio.sleep(5 + attempt * 5)

async def main():
    t, meta, lst = 0.4, [], []
    for i, seg in enumerate(cfg["segments"]):
        w = await one(i, seg)
        # Anchor each gap to the last spoken word.
        p = f"{out}/seg{i:02d}.mp3"
        end_speech = w[-1]["s"] + w[-1]["d"]
        meta.append({"id": seg["id"], "text": seg["text"], "t0": t, "end": t + end_speech,
                     "words": [{"w": x["w"], "s": round(t + x["s"], 3), "e": round(t + x["s"] + x["d"], 3)} for x in w]})
        lst.append((p, t))
        print(f"{seg['id']:9s} {t:6.2f} -> {t + end_speech:6.2f}", flush=True)
        t += end_speech + seg["gap"]
    total = t + 1.2
    # build raw voice track by placing each segment at its time
    inputs, filt = [], []
    for k, (p, st) in enumerate(lst):
        inputs += ["-i", p]
        filt.append(f"[{k}:a]adelay={int(st*1000)}|{int(st*1000)},apad[a{k}]")
    filt.append("".join(f"[a{k}]" for k in range(len(lst))) + f"amix=inputs={len(lst)}:normalize=0,atrim=0:{total}[m]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "[m]",
                    "-ar", "48000", f"{root}/voice/voice_raw.wav"], check=True)
    json.dump({"total": round(total, 3), "segments": meta}, open(f"{root}/voice/words.json", "w"), indent=1)
    print("total", round(total, 2))
asyncio.run(main())
