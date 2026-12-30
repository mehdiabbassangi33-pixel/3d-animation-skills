# ONE CANNONBALL TOO MANY — a Rick-style 3D short, in Bloodshot

Vertical 1080×1920 · 30 fps · 10 s · silent-film caption cards + synthesized score (no voice needed).
Idea #1 of the five scored in [IDEAS.md](IDEAS.md); shot-by-shot direction in [SHOT_TABLE.md](SHOT_TABLE.md).

## Watch it now (preview render)

`out/rick_bloodshot_short.mp4` — rendered here from the shot table (see "Two routes" below).
Re-render any range yourself:

```sh
python3 -m venv .venv && .venv/bin/pip install pillow numpy imageio imageio-ffmpeg   # one-time
.venv/bin/python rick-bloodshot/render_preview.py --size 540x960 --frames 0,90,180,238 --stills out/stills   # test stills first (Rick rule)
.venv/bin/python rick-bloodshot/render_preview.py --size 1080x1920                                            # master + audio + QA
```

## The native Bloodshot film

`bloodshot/one_cannonball.blood` is the same shot table written in Blood
(celadon lathe/light rig + copper_relay BeatGrid clock). It was authored
against the pinned Bloodshot 0.1 / Blood 0.0.23 APIs in your `bloodshot-dev.zip`
but **not compiled in the sandbox** (native build needs Clang-C23, Vulkan +
wgpu-native, FFmpeg-8 dev headers and glslc — see `docs/setup.md` in that zip;
the sandbox has none of these and 2 CPU cores). On your machine:

```sh
cp bloodshot/one_cannonball.blood <bloodshot-dev>/src/examples/flagship/
cd <bloodshot-dev>
./scripts/bloodshot setup
./scripts/bloodshot verify one_cannonball            # expect CLEAN (300 frames @30fps)
./target/one_cannonball --stills target/cannon --at f0,f180,f238 --json
./target/one_cannonball --still target/iron.png --at f180 --set iron=0.25   # judge by the shadow, not the gleam
./scripts/bloodshot render one_cannonball target/one_cannonball.mp4
./scripts/bloodshot qa target/one_cannonball.mp4
```

What the plate carries vs. the preview: the Bloodshot film has the 3D world,
cannon lathe, ball arc with shutter motion blur, camera bells, 3-point light,
caption cards and the beat-locked score. The preview additionally has the
bean-head **card puppets** (captain/sailor acting), muzzle-flash star, smoke
and splash droplets. Porting those into the plate is the next step: flat
`Mesh3D.panel()` instances billboarded per frame (head cards) with
`moving_instance_trs` limb panels, poses taken 1:1 from `render_preview.py`'s
`captain_pose()` / `sailor_pose()` — the shot table is identical, only the
renderer changes. That is exactly the ricksclips skill's two routes
(fast preview → studio recipe).

## Which skills were used (all from this repo's zips)

| Skill | What it contributed |
|---|---|
| **bloodshot** (`bloodshot-dev.zip`) | `t_ns -> Frame` determinism, BeatGrid fire contact shared by flash/recoil/sound, celadon lathe + `Camera3D.photograph` + area-light rig, `verify … CLEAN` gate, `--set` iron/key_width params |
| **ricksclips-style-shorts** | The look: bean-head cards in a lit painted 3D world; STYLE_NUMBERS timing (17 f heave cycles, +7 f reactions, 1 f face swaps, 1 f +2.2 % impact zoom, bell camera); one-sheet shot table; still-frame QA |
| **cartoon-shorts-skill** | "One strange gag, somebody always doing the thing"; captions-first storytelling for a silent cut |
| **claude-animation-skills / zach-d-films** | Rejected for shot #1 (voice-led format) — documented in IDEAS.md with the other benched ideas |
| **Cartoon_Shorts_Skill (salted-cows kit)** | Copy-don't-remodel: cannonball pyramid = one mesh instanced 4× |

## Asset & license note

Everything (world, characters, captions, score) is generated in code in
`render_preview.py` — no downloaded models, textures, fonts beyond DejaVu
(system), or sampled audio. The `skills_extracted/` tree used to read your
zips is not part of the deliverable.
