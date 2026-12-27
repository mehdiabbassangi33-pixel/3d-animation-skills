# What if you dropped a bowling ball off a skyscraper?

A 26.7 s, 9:16 Zach D. Films-style 3D explainer short made with the
`zach-d-films` skill from `claude-animation-skills-main.zip` in this repo
(the skill's three.js engine: procedural cartoon people/props, blue studio
sky, slow-motion impact, red force-ripple, whip cuts and 1–3 word captions).

**Finished film:** `what-if-bowling-ball.mp4` (1080×1920, 24 fps, voiceover).

## Script (script.json)

> What if you dropped a bowling ball off a skyscraper?
> Some people think it would smash straight through the street.
> But gravity never stops pulling, so it keeps speeding up.
> Air barely slows it, because the ball is small, heavy, and dense.
> From three hundred metres up, it could hit the ground at over two hundred
> kilometres an hour.
> That is enough to crack the pavement, and crush a car roof like a tin can.
> But no, it is not going to tunnel through the Earth.

Facts: a 7 kg bowling ball (Ø ≈ 21.8 cm) has a terminal velocity near
285 km/h, so from ~300 m it is still accelerating most of the way down and
lands at well over 200 km/h carrying ~15–20 kJ — easily enough to crack
pavement and crush a car roof, not enough to tunnel anywhere.

## Shots (src/shots.js, cuts on voiceover sentences)

1. Rooftop — hi-vis man holds the ball over the edge, drops it.
2. The misconception — fantasy smash straight through the street tiles.
3. The "But" twist (dip to black) — gravity speeds it up past the tower face.
4. "Air barely slows it" — close airflow, then a beach-ball-vs-bowling-ball drop.
5. 300 m up — riding the fall, ground rushing closer.
6. 200+ km/h — ball grows toward the pavement, cut at the moment of impact.
7. Slow-motion replay — pavement cracks, red ripple, debris.
8. Car roof crushes like a tin can (roof tilts/squashes).
9. Payoff wide — crater + crushed car + dropped jaw. No tunnel.

## How it was made (following the skill's steps)

Engine copied from `skills/zach-d-films/engine/`; new props (bowling ball,
beach ball, car, buildings, crater) are local to `src/shots.js`.
Voiceover was generated per sentence and assembled with the same
trim/gap logic as the kit's Kokoro writer (`audio/lines.json` holds the
sentence timings; word timings in `audio/vo.words.json` are syllable-weighted
within each sentence, then run through the skill's `captions.py`).
Stills were checked shot-by-shot (`stills/`) before the full render.

Sandbox adaptations (this environment has no GPU and blocks the Playwright
CDN): Chromium came from the npm package `@sparticuz/chromium` via
`CHROME_EXE` (see `render.mjs`), WebGL ran on SwiftShader, and the internal
render size was lowered to 540×960 in `src/main.js` / `index.html` /
`render.mjs`, then upscaled to 1080×1920 with lanczos in the final ffmpeg
step (skill step 7), loudnormed to −14 LUFS. On a normal machine, restore
720×1280 there and render at 30 fps for full quality.

## Re-render

```bash
npm install   # three + playwright (kit/package.json)
# voice: put your take at audio/vo.wav, timings via kit/words.py, then
# python3 captions.py audio/vo.words.json  -> paste into src/shots.js
node render.mjs stills 1.2,20.2 stills-check
node render.mjs video silent.mp4 30
ffmpeg -i silent.mp4 -i audio/vo.wav -map 0:v -map 1:a \
  -vf scale=1080:1920:flags=lanczos -c:v libx264 -crf 17 -pix_fmt yuv420p \
  -af "apad,loudnorm=I=-14:TP=-1.5" -c:a aac -b:a 192k -shortest \
  what-if-bowling-ball.mp4
```

Live preview: serve this folder (`python3 -m http.server 8000`), open
`index.html`, click to play with `audio.m4a`.
