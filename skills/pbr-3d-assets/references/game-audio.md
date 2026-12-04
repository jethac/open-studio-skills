# Game Audio

Use this reference for music, SFX, ambience, and spoken character lines.
Generate audio using any configured OpenAI-compatible audio/TTS endpoint,
local audio models (AudioCraft/MusicGen, AudioLDM, Kokoro/Piper TTS), or CC0
sound libraries, then normalize and mix locally with `ffmpeg` for predictable
in-game loudness.

## Generation workflows

- **SFX & Ambience:** describe one isolated sound per prompt (e.g. `"short isolated sword impact, dry studio recording, no music"`, `"single heavy wooden door slam, close microphone, no ambience"`).
- **Instrumental Music:** specify mood, tempo, instrumentation, and `"instrumental, no vocals"` when lyrics are unwanted (e.g. `"instrumental cozy forest loop, warm marimba and soft strings, no vocals"`).
- **Spoken Lines (TTS):** via any OpenAI-compatible `POST /v1/audio/speech` endpoint or local TTS (Kokoro / Piper). Lock one voice per speaking entity and reuse it across all lines for that character.

## Scope

- Music: at most two looping tracks for a small game; one per major scene is usually enough.
- SFX: prioritize the primary verb, damage/feedback, pickup/reward, important environment, then one ambience layer. Keep small games to roughly five essential effects.
- Voice: lock one voice per speaking entity and reuse it. Keep lines short enough not to block gameplay.
- Save final processed assets (`.mp3` / `.ogg` / `.wav`) under the project `public/assets/audio/` directory.

## Prompt rules

- Describe one sound per SFX prompt. Do not request a complete mixed scene.
- State `no music`, `no voice`, or `no ambience` when isolation matters.
- Music prompts specify mood, tempo, instrumentation, and `instrumental / no vocals` when lyrics are unwanted.
- Voice prompts contain the exact line; keep performance cues concise.
- Preserve the game's STYLE FORMULA conceptually through material, era, energy, and tonal language even though audio is not visual.

## Mix and ear safety

Normalize locally with `ffmpeg` (`loudnorm` filter) before wiring clips into the game:

- **Voice:** target around `-6 dBFS` (`I=-16`, `TP=-3`).
- **SFX:** target around `-10 to -12 dBFS` (`I=-18`, `TP=-3`).
- **Music:** target around `-18 to -20 dBFS` (`I=-24`, `TP=-3`).
- **Final true peak:** at or below `-3 dBFS` (`TP=-3`).

Example `ffmpeg` normalization command (music loop -> Web-ready OGG/MP3):

```bash
ffmpeg -y -i raw_music.wav \
  -af "loudnorm=I=-24:TP=-3:LRA=7,afade=t=in:st=0:d=0.05" \
  -c:a libopus -b:a 96k public/assets/audio/music_forest.ogg
```

Voice stays above SFX; SFX stays above music. Loop ambience/music in playback code and add short fades (`50ms`) at loop boundaries to prevent clicks. Never stack raw model outputs at full gain.

## Verification

- Every audio manifest row resolves without a 404.
- Autoplay restrictions are handled: start/resume the `AudioContext` from a user gesture.
- Pause or mute audio when the page loses focus (`visibilitychange`) if that matches the game profile.
- The game remains playable with sound disabled.
- Test on phone speakers as well as headphones when mobile is in scope.
