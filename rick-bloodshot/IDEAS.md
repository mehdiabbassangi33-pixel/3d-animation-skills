# 5 working ideas — mined from the skills in this repo

Sources read from your zips: `bloodshot-dev` (SKILL + first-film + celadon/copper_relay),
`ricksclips-style-shorts` (SKILL, PROMPTS, STYLE_NUMBERS, starter deck shot),
`cartoon-shorts-skill`, `claude-animation-skills` (zach-d-films, stick-figure, anthropic …),
`Cartoon_Shorts_Skill` (salted-cows story kit).

## How a "working idea" was scored

An idea only counts as *working* if it passes the checks your own skills impose:

| # | Test (source skill) |
|---|---|
| H | **Hook:** frame 0 already mid-action, ONE protagonist doing a physical action in cycles, looking at the lens (ricksclips PROMPT 7) |
| P | **Phone-read:** the whole gag reads at 540×960 with the sound off; figure 25–60 % of frame height in the hook (STYLE_NUMBERS) |
| C | **Contacts:** every hand/prop contact is explicit and checkable — "nothing goes through anything" (PROMPT 5) |
| B | **Bloodshot-buildable:** hero prop comes from `Mesh3D.lathe/sphere/slab`, motion from `BeatGrid` + `moving_instance_trs`, light from celadon-style area lights |
| A | **Rick acting:** anticipation 4–6 f → action 1–2 f → overshoot/settle; others react 6–9 f later; faces swap in 1 f |
| $ | **Payoff in ≤10 s** with one hero beat on a BeatGrid contact (bloodshot copper_relay lesson) |

Scores 0–2 per row (max 12). 

## The five

### 1. ⭐ ONE CANNONBALL TOO MANY — **WINNER (11/12)**
A pirate captain hauls a comically oversized cannonball across the deck (heave cycle every ~17 f,
hands ON the ball the whole way), pats it into the cannon muzzle, steps back smug. His sailor pulls
the lanyard on the beat: recoil, smoke, 1-frame zoom accent — and the ball arcs over the rail and
lands *perfectly* in a bucket sitting in a little rowboat below. Smug thumbs-up to lens. Caption cards: `HEAVY… LOADED. READY… FIRE! BULLSEYE.`

- H2 P2 C2 B2 A2 $1 — winner because every Rick contact is a *place*, not a wish: hands→ball,
  ball→muzzle, muzzle→arc→bucket. The ball flight is one `moving_instance_trs` parabola (bloodshot
  camera.md); the cannon is one celadon-style `Mesh3D.lathe`; the fire contact is one copper_relay
  BeatGrid beat shared by flash, recoil, zoom accent and the boom. Reuses the starter's proven deck
  set (mast, lantern, rum barrel) without copying its sword gag.
- Built below as both a Bloodshot film (`bloodshot/one_cannonball.blood`) and a rendered preview
  from the same shot table (`render_preview.py` → `out/rick_bloodshot_short.mp4`).

### 2. The sword at the captain's neck — the starter's own shot (9/12)
Captain chewing unaware; swordsman drops a katana to his neck; he turtles his head in, then grins smug at the lens.
H2 P2 C2 B1 A2 $0 — already directed frame-by-frame in your starter (`direction.ts`: DROP/IMPACT,
turtle overshoot, 1 f smug swap) so the acting is proven. Loses on B/$: the payoff is a held blade,
not a Bloodshot 3D hero action, and it is the tutorial gag itself — your skill says copy *how* they
work, never their gags. **Kept as the fallback** if you want the next short shot-for-shot true.

### 3. The rum-barrel chase (8/12)
A barrel breaks loose on the rolling deck; captain chases it in a loop, catches it by the rim, sits on it triumphant.
H2 P2 C0 B2 A2 $0 — derby-friendly and lathe-barrel-native to Bloodshot, but C fails: a rolling barrel
under moving hands is exactly the contact class your collision check exists to catch, and the deck
roll makes feet slip. Doable later with the pass-through check running; too risky for shot #1.

### 4. "Could a cannonball stop a falling…?" — zach-d-films what-if (7/12)
Question structure, slow-mo impact, red force ripple, 1–3 word captions to a voiceover.
H1 P2 C1 B2 A1 $0 — the format is proven in your repo (worked example ships), but it is *voice-led*:
without a recorded VO the captions have nothing to land on, and 29 s/9 shots is the wrong first
Bloodshot build. Park it until you record a voice; WhisperX is already in the repo for word timings.

### 5. Salted cows crossing the river (5/12)
The big kit story in `Cartoon_Shorts_Skill`: crowd, river, flood, Wall-Street ending.
H0 P0 C0 B1 A2 $2 — magnificent and completely wrong for a first render: fluid sim, crowd copies,
market set, 50–80 s script (cartoon-shorts format). It is a season, not a short. The *idea* that
survives from it: one uniform copied many times beats modelling a crowd (used here for the ball pile).

*(Also reviewed and benched: anthropic locked-horizon traveller — one horizon, hard-cut worlds.
It fights both briefs: Rick needs one continuous lit world and a bell camera; Bloodshot's shutter
model wants moves, not cuts. Stick-figure eye-patch explainer — voice-led, no 3D hero prop.)*

## Verdict

Build **#1** now. It is the only idea that is simultaneously a proven Rick shot-shape (starter deck,
STYLE_NUMBERS acting/camera numbers), a native Bloodshot lesson (celadon lathe + light, copper_relay
contact beat + synth sound), and checkable frame-by-frame (hands on ball, ball in muzzle, ball in bucket).
