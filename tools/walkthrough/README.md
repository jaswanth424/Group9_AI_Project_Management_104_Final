# Walkthrough video

These scripts record the 3 to 4 minute CarePath walkthrough in a hidden browser. They never use the real mouse or keyboard.

1. Start the app on port 8000.
2. Run `node record.cjs` from this folder. It loads the live point, plays the nurse and admin story with captions, and writes the frames and `frames.txt`. Add `--shots` for a quick check with one still per caption.
3. Turn the frames into a video with ffmpeg (the copy that comes with CapCut works):
   `ffmpeg -f concat -safe 0 -i frames.txt -vf "fps=60,format=yuv420p" -c:v h264_nvenc -cq 20 CarePath_Walkthrough.mp4`
4. Run `node reset.cjs` to put the app back at the live point.

The scripts need ffmpeg on the PATH and `playwright-core` (run `npm install playwright-core` in this folder). The captions are in `record.cjs` and the cursor, captions and title cards are drawn by `overlay.js`.
