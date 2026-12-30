# ONE CANNONBALL TOO MANY — one sheet (shot table)

Format: 1080×1920 master / 540×960 test, 30 fps, 300 f = 10.0 s. BeatGrid 120 BPM (1 beat = 15 f).
Every gag is anchored to a frame/beat, not a vibe. Camera: smoothstep bells, one peak per move,
+2.2 % zoom for exactly 1 f at IMPACT (f180), slow creep in every hold — never dead, never shakes.

| Frames | Beat | Picture | Acting (Rick numbers) | Caption | Sound |
|---|---|---|---|---|---|
| 0–90 | 1–6 | Deck, golden light. Captain already mid-heave, ball in his hands, eyes to lens. Camera pushes in (wide→close bell). | Heave cycle every 17 f: crouch antic. 4 f → surge 3 f → strain hold; walk phase = distance/0.6 m; chew→strain face swaps 1 f; sailor winds his match in bg | `HEAVY…` | Plucked riff, barrel-creak thuds on each heave |
| 91–140 | 7–9 | Ball reaches cannon, rolls up to the muzzle and plugs it. | Captain pats ball 2× (over/… tap-tap 6 f apart), face → smug 1 f swap, steps back 6 steps (planted feet, bob 5 %) | `LOADED.` | Tick on the pat/contact |
| 141–179 | 10–11 | Sailor at the lanyard, match lit (spark jitter). Captain covers ears, peeks through fingers. | Sailor pull antic: lean back 5 f. Captain `turtle` squash + overshoot settle 8 f | `READY…` | Riser into the beat |
| **180** | **12** | **FIRE.** Muzzle starburst (1 f), smoke ring, cannon recoils 0.28 m and springs back. Ball launches. | Sailor shock face at f187 (+7 f reaction); his bandana knot pops up, lands f~200 | `FIRE!` | Boom on beat 12 — same clock as flash+recoil (copper_relay rule) |
| 181–237 | 13–15 | Ball arcs over the open rail toward the rowboat below right-front. Camera pulls wide (reveal bell). | Captain peeks up, follows ball with eyes/head tilt; sailor leans over rail | `…` | Air whoosh, riff continues |
| 238–260 | 16–17 | Ball lands **in the bucket** in the rowboat. Splash droplets, boat rocks, rings on the sea. | Boat roll overshoot/settle; captain → grin | `BULLSEYE.` | Splash on contact beat 16 |
| 261–299 | 18–20 | Hold wide: bucketed ball, smug captain thumbs-up to lens, sailor cheers (arms up, bounce). Sea/sail/lantern keep living. | Cheer bounce 0.53 s cycle; end face = smug hold | `BULLSEYE.` | Riff out |

## World (built once, reused)
Deck planks (3 ochre tones + seams) · hull fascia · mast + billowed patched sail + rigging ·
far rail + posts · open gunwale gap where the cannon aims · cannon (lathe barrel, carriage, wheels) ·
cannonball pyramid (1 mesh copied — the salted-cows lesson: copy, don't remodel) · rum barrels ·
crates · rope coil · lantern (real warm pool + violet shadow side) · sea grid with moving wave phase ·
rowboat + bucket · clouds. Sun: warm key low-left-back, violet shadows, fog only by distance,
fixed shine on every head/ball in every frame.

## Checks (run before showing anyone — ricksclips step 6)
1. Still-frame meter: mean frame-diff every 0.5 s ≥ p10 band; no frozen span ≥ 12 f.
2. Contacts by construction + spot-check stills at f0/90/140/180/238: hands on ball, ball on muzzle,
   ball in bucket, feet planted, nothing crosses a face.
3. Hook test: frame 0 alone reads as "man hauling cannonball" at phone size.
4. Flash safety: muzzle flash is 1 f at f180 only — ≤1 flash/second, no strobing.
5. Bloodshot: `./scripts/bloodshot verify one_cannonball` → `CLEAN`, then stills at f0/f180/f238
   approved before any 60 fps render (bloodshot SKILL steps 2–4).
