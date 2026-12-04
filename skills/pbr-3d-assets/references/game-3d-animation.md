# Animated 3D Characters (rigged GLB pipeline)

> **Asset reference for game-generation.** Use for ANIMATED (rigged, multi-clip)
> GLB characters in 3D games — walk/run/attack clips, FBX→GLB conversion that
> preserves all clips, CC0 character sources, image→3D→rig→animations
> pipelines (Meshy API, Tripo3D API, or local Hunyuan3D/TRELLIS + rig transfer),
> and the procedural branch for non-humanoid creatures.
> Style: concept/reference images for 3D follow the
> 3D rules in `game-stylization.md` §8 (white background, three-quarter
> isometric view, formula in the concept prompt, token in `texture_prompt`).

Static image-to-3D meshes (local Hunyuan3D / TRELLIS / SAM3D, or Meshy preview)
only produce STATIC meshes. When a game needs characters that walk/run/attack
in Three.js or a game engine, use one of the verified paths below.

## Decision table

| Need | Path |
|---|---|
| Stylized game character, fast, zero manual steps | CC0 packs (KayKit/Quaternius) → convert via `scripts/fbx2glb.py` → done |
| CUSTOM character from text/image, fully local, zero API cost | Generate T-pose ref via `scripts/generate_image.py` → local static mesh (Hunyuan3D / TRELLIS / SAM3D) → `scripts/rig_transfer.py` with a CC0 donor FBX (skinning quality depends on donor/target match) |
| Custom-look humanoid, best free skinning quality | Generate T-pose ref → user runs Mixamo manually (no API!) → user gives FBX → convert via `scripts/fbx2glb.py` |
| Fully automated 2D→animated GLB, cloud API | **Meshy API** (`game-meshy-api.md`, `MESHY_API_KEY`): image-to-3d (`pose_mode: t-pose`) → `/rigging` → `/animations` → `scripts/glb_merge_anims.py`. **Before any submit read `game-meshy-input-rules.md`.** |
| Non-humanoid CREATURE (dragon, quadruped, snake, spider, fish) | Auto-rig is humanoid-only (non-bipeds rig poorly or fail). Options: (a) **Tripo3D API** (`TRIPO_API_KEY`) — rig types `quadruped`/`hexapod`/`octopod`/`avian`/`serpentine`/`aquatic` + locomotion presets; (b) **Procedural branch — VERIFIED on a dragon**: build skeleton+weights+sine clips in headless Blender, `game-procedural-animation.md` + `scripts/proc_rig_dragon.py`/`proc_weights.py`/`proc_anim_dragon.py` |
| Non-rigged props (doors, drones, slimes, turrets) | Procedural animation in Three.js code — no rig needed |

**Mixamo has NO official API.** Internal REST API exists but auto-rig marker
placement is interactive-only; browser automation is fragile (Adobe login,
captcha). Don't promise Mixamo automation — frame it as "one manual step,
once per character".

## Step 1 — Headless Blender setup

Ensure Blender 4.x is available on `$PATH` (`blender -b --version`).

On headless Linux servers without root (`apt-get install` unavailable), download
the portable Linux tarball and extract required X11/GL runtime libs locally:

```bash
mkdir -p blender && cd blender
curl -sL -o blender.tar.xz https://download.blender.org/release/Blender4.2/blender-4.2.3-linux-x64.tar.xz
tar xf blender.tar.xz
# If libSM.so.6 / libGL errors occur on a minimal server:
mkdir -p aptstate aptcache libs deb
apt-get -o Dir::State::Lists=./aptstate -o Dir::Cache=./aptcache -o Debug::NoLocking=1 update
cd deb && apt-get -o Dir::State::Lists=../aptstate -o Dir::Cache=../aptcache -o Debug::NoLocking=1 \
  download libsm6 libice6 libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 libgl1 libglx0 libglvnd0 libegl1 libopengl0
for d in *.deb; do dpkg -x "$d" ../libs/; done
export LD_LIBRARY_PATH=$(pwd)/../libs/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH
../blender-4.2.3-linux-x64/blender -b --version
```

## Step 2 — FBX → GLB with ALL animation clips

**CRITICAL PITFALL:** naive `import_scene.fbx` + `export_scene.gltf` exports
only ONE clip (the active action, e.g. `Rig|T-Pose`) even when 76 actions
imported. Fix: push every action onto an NLA track before export, and export
with `export_animation_mode='NLA_TRACKS'`. Use `scripts/fbx2glb.py`:

```bash
blender -b -P scripts/fbx2glb.py -- input.fbx output.glb
```

This also strips `Rig|` / `Armature|` / `mixamo.com|` prefixes so Three.js
clip names are clean (`Idle`, `Walking_A`, ...), recomputes normals outward,
and forces materials to OPAQUE (see Material pitfall below).

## Step 3 — Verify the GLB

Run `python3 scripts/glb_inspect.py output.glb` (stdlib-only) — prints clip count,
clip names, skins/meshes/images, material alphaMode, and root-bone scale
channels per clip. A correct character GLB has skins ≥ 1 and the expected
clip count. If clips == 1 and the name contains `T-Pose`, the NLA step was
skipped. If any clip's root scale ≠ 1.0, see the Meshy scale pitfall below.

## Step 4 — 2D image → animated GLB (local rig transfer)

Full chain with zero external 3D API fees:

1. Generate a character concept in **strict T-pose**, 3/4 view, plain pure
   white background, full body, matte materials (`scripts/generate_image.py`
   with `game-stylization.md` §8 rules). T-pose matters — the donor skeleton's
   rest pose is T-pose.
2. Convert image → static textured GLB using a local GPU model (Hunyuan3D 2.0 /
   TRELLIS / SAM3D) or Meshy/Tripo image-to-3D.
3. Run `scripts/rig_transfer.py` — borrows the skeleton + ALL animations from a
   rigged donor FBX (KayKit knight or any Mixamo rig):
   `blender -b -P scripts/rig_transfer.py -- target_static.glb donor.fbx out.glb`
   It scales/aligns the donor armature to the target's bbox, transfers skin
   weights, fixes normals, exports all clips via NLA tracks.

**Critical pitfalls baked into the script (do not regress):**
- `parent_set(type='ARMATURE_AUTO')` (bone heat) FAILS on image-to-3D meshes
  ("failed to find solution for one or more bones") — photogrammetry-style
  topology. Use **Data Transfer of vertex weights from the donor's body
  meshes** instead (`data_transfer`, `VGROUP_WEIGHTS`, `POLYINTERP_NEAREST`).
- `data_transfer` direction: with `use_reverse_transfer=False` it goes
  **ACTIVE → SELECTED** — the weight source must be the ACTIVE object. Getting
  this backwards silently produces 0 weighted verts (and `skins: 0` in the
  exported GLB). Always verify weighted-vert count > 0 before export.
- One donor (e.g. a one-time manual Mixamo session, or KayKit) animates
  unlimited generated characters — the donor is reusable.

Quality limits to state honestly: skinning quality depends on donor/target
proportion similarity; humanoid T-pose targets only; thin dangling parts
(capes, skirts) inherit approximate weights.

## Step 5 — Meshy clip merge + root-scale check (MANDATORY for Meshy)

Meshy returns one GLB per animation. Two merge options:

- **No Blender needed (preferred for Meshy outputs):**
  `python3 scripts/glb_merge_anims.py rigged.glb walk.glb:Walk run.glb:Run idle.glb:Idle attack.glb:Attack out.glb`
  — stdlib-only, remaps clips by node NAME, applies the root-scale fix and
  OPAQUE patch automatically.
- Blender path (when the scene needs other edits anyway):
  `blender -b -P scripts/merge_anim_glbs.py -- rigged.glb idle.glb:Idle attack.glb:Attack out.glb`.

**Scale pitfall (verified bug):** Meshy *library* animations (via
`/animations`) can bake a scale factor into the root bone's scale channel
(observed: `Hips` scale 1.176 on `idle` while walk/run from the rig were 1.0)
— the character visibly "grows" when that clip plays. Fix after every merge:
check root-bone scale channels in all clips; if min/max ≠ 1.0, zero the scale
to 1.0 AND divide the same clip's root translation by the same factor
(otherwise the character floats). Both merge scripts do this automatically;
`glb_inspect.py` reports it.

## Material pitfall — alphaMode: BLEND masquerading as inverted normals

FBX import into Blender often sets materials to blend/transparent; the export
inherits it as glTF `alphaMode: BLEND`. In Three.js BLEND renders without
depth-write and sorts by object centers, so back faces (face, helmet
interior) draw ON TOP of front faces — visually identical to inverted
normals, but geometry is fine. Telltale difference: with BLEND you see
correctly-lit "innards"; with truly inverted normals the model is dark/black.

Fix layers (all baked into the scripts):
1. **Geometry**: `normals_make_consistent(inside=False)` on every mesh before
   export. Sanity check: mean dot(poly normal, poly center − mesh centroid)
   should be positive.
2. **Material**: force `alphaMode: OPAQUE` + `doubleSided: true`. Belt and
   suspenders: `scripts/glb_patch.py` (stdlib) patches the JSON chunk of any
   existing GLB directly — use it on files you didn't export yourself.
3. **Renderer side**: thin one-sided surfaces (capes, cloth planes) still look
   "inverted" from the back in Three.js — `material.side = THREE.DoubleSide`.
4. **Cache trap**: after re-exporting a fixed GLB to a deployed site, the CDN
   keeps serving the old file despite hard refresh — version the filename
   (`knight_v2.glb`) or use content-hashed URLs instead of fighting the cache.

## Headless-browser limitation

Automated headless browsers often lack WebGL (`webglAvailable: false`) —
a Three.js viewer renders as a blank canvas in headless screenshots even
when it works fine. Verify via DOM/console probes (button count, mixer
status text, `fetch` HEAD/200 on the GLB, Blender viewport renders) and ask
the user to confirm live WebGL visuals in their own browser.

## CC0 asset sources (no attribution, commercial OK)

- **KayKit Adventurers** — `git clone --depth 1 https://github.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0.git`
  → `addons/kaykit_character_pack_adventures/Characters/gltf/*.glb` already
  contain all 76 clips (Knight, Mage, Rogue, Barbarian + Rogue_Hooded); the
  `Characters/fbx/` versions are the conversion test bed. Clips include Idle,
  Walking_A/B/C, Running_A/B, Jump_*, 1H/2H_Melee_Attack_*, Spellcast_*,
  Block*, Death_A/B, Dodge_*, Hit_*, Sit_*, Cheer, Interact, PickUp, Throw.
- **Quaternius** (quaternius.com) — low-poly animated characters, CC0.
- **Kenney** (kenney.nl/assets) — game kits, CC0.

## Delivery & Three.js consumption

- In Three.js consume via `GLTFLoader` + `AnimationMixer`;
  `mixer.clipAction(THREE.AnimationClip.findByName(gltf.animations, 'Idle'))`.
- Cross-fade clips: `next.reset().fadeIn(0.25).play(); prev.fadeOut(0.25)`.
- Clean up Blender intermediates / tarballs after exporting final GLBs into
  your project `public/assets/` or R2 bucket so workspaces don't bloat.

## Support files

- `scripts/fbx2glb.py` — Blender CLI converter preserving all clips (NLA tracks, normals fix, OPAQUE).
- `scripts/glb_inspect.py` — stdlib GLB inspector: clips, skins, alphaMode, root-scale channels.
- `scripts/glb_patch.py` — stdlib JSON-chunk patcher: force OPAQUE/doubleSided on any GLB.
- `scripts/rig_transfer.py` — static GLB + rigged donor FBX → animated GLB (Step 4).
- `scripts/glb_merge_anims.py` — stdlib merger of single-clip GLBs (Meshy outputs) + root-scale fix, no Blender (Step 5).
- `scripts/merge_anim_glbs.py` — same merge via Blender CLI (when Blender is already in play).
- `scripts/proc_rig_dragon.py` — procedural skeleton from bbox analysis (non-humanoids).
- `scripts/proc_weights.py` — distance-based skin weights (ARMATURE_AUTO is broken headless).
- `scripts/proc_anim_dragon.py` — sine-based idle/fly clips baked to keyframes.
- `references/game-meshy-api.md` — Meshy API pipeline: image→3D→rig→animations, endpoints, stuck-refine recovery, costs.
- `references/game-meshy-input-rules.md` — pre-submit rules: input-image validation, `pose_mode`, low-poly paths, polycount budgets.
- `references/game-procedural-animation.md` — non-humanoid branch: skeleton/weights/clip recipes per creature type, vision-QC loop.
