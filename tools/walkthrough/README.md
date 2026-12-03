# Walkthrough video

These scripts record the CarePath walkthrough (just under 5 minutes) in a hidden browser and add a voice-over. They never use the real mouse or keyboard.

`scenes.json` holds every scene: the caption title and text, and the line the narrator says. Each scene stays on screen until its narration has finished and its caption has had time to be read (about 200 words a minute).

1. Start the app on port 8000.
2. `python tts.py` makes one voice clip per scene in `voice/` with the Microsoft Edge voice Ava (`pip install edge-tts`). The text is sent to Microsoft's online speech service. It writes `durations.json`. To redo only some lines, name them: `python tts.py intro outro`.
3. `node record.cjs` loads the live point, plays the nurse and admin story, and writes the frames, `frames.txt` and `cues.json` (when each scene starts). Add `--shots` for a quick check with one still per scene.
4. Make the captioned video with ffmpeg (the copy that comes with CapCut works):
   `ffmpeg -f concat -safe 0 -i frames.txt -vf "fps=60,format=yuv420p" -c:v h264_nvenc -cq 20 CarePath_Walkthrough.mp4`
5. `python mix.py CarePath_Walkthrough.mp4 CarePath_Walkthrough_Narrated.mp4` lays each voice clip at its scene and adds the voice track.
6. For a clean copy with no captions, for a presenter to talk over, run `node record.cjs --clean`. It keeps the same pacing and writes `frames-clean/` and `frames-clean.txt`. Encode it the same way as step 4.
7. `node reset.cjs` puts the app back at the live point.

The scripts need ffmpeg on the PATH and `playwright-core` (run `npm install playwright-core` in this folder). The cursor, captions and title cards are drawn by `overlay.js`.
