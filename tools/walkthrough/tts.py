import asyncio, json, sys, pathlib, subprocess, wave
import edge_tts
FF = "ffmpeg"  # ffmpeg must be on the PATH
d = json.loads(pathlib.Path("scenes.json").read_text(encoding="utf-8"))
out = pathlib.Path("voice"); out.mkdir(exist_ok=True)
async def main():
    only = sys.argv[1:]
    durs = json.loads(pathlib.Path("durations.json").read_text()) if only else {}
    for s in d["scenes"]:
        if only and s["id"] not in only: continue
        mp3 = out / f"{s['id']}.mp3"; wav = out / f"{s['id']}.wav"
        await edge_tts.Communicate(s["say"], d["voice"], rate=d["rate"]).save(str(mp3))
        subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", str(mp3), "-ar", "48000", "-ac", "2", str(wav)], check=True)
        with wave.open(str(wav)) as w: durs[s["id"]] = round(w.getnframes() / w.getframerate(), 2)
        print(s["id"], durs[s["id"]])
    pathlib.Path("durations.json").write_text(json.dumps(durs, indent=1))
    print("total", round(sum(durs.values()), 1))
asyncio.run(main())
