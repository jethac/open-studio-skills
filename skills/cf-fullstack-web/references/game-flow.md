# Game flow — real-time browser games on Cloudflare Workers + Durable Objects

A browser game on Cloudflare Workers uses **Durable Objects for real-time
multiplayer rooms** (or single-player sessions with persistence) paired with pure
deterministic game logic. Same `wrangler` deployment pipeline as websites and
apps; what differs is the pure logic module and the WebSocket room contract.

## Architecture & File Layout

| File | What it is | Edit? |
| --- | --- | --- |
| `src/logic.ts` (or `src/logic.js`) | **The game** — pure state functions | **Yes, this is the game** |
| `public/index.html` + `src/client.ts` (or React canvas route) | The screen and the input | **Yes** |
| `src/room.ts` | Durable Object: WebSockets, state, fan-out | Rarely |
| `src/server.ts` | Worker fetch handler routing `/ws/<room>` to the DO | Almost never |

The six pure exports in `logic.ts`: `meta`, `setup`, `validateAction`,
`applyAction`, `isGameOver`, `viewFor`. Keep `logic.ts` deterministic and pure:
no external network/DOM imports, no `Date.now()` / `Math.random()` inside
reducers (pass seed/timestamp via action or setup if needed), and keep state
JSON-serializable so Durable Object storage can snapshot and restore rooms.

Two rules that decide whether a multiplayer game is trustworthy:

- **`validateAction` is the only defense.** The client is untrusted and can send
  any action at any time. Whose turn it is, whether the move is in range,
  whether the target is legal — all of it belongs there on the server/DO side.
- **`viewFor` is how you hide information.** What it returns is the *only* thing
  that player receives over the WebSocket. For a card game return that player's
  hand and everyone else's card *count*, never the full state.

## Build, test, and deploy (`wrangler`)

```bash
npm run typecheck
npm run test          # e.g. vitest + @cloudflare/vitest-pool-workers for DO WebSockets
npm run build
npx wrangler deploy
```

Declare the Durable Object binding in `wrangler.jsonc` (`durable_objects.bindings`
+ `migrations` with `new_sqlite_classes` or `new_classes`) and export the DO
class from `src/server.ts`.

Play-test locally with `npx wrangler dev` and open two browser tabs on
`http://localhost:8787/ws/<room>` (rooms are per-path, so two tabs targeting
the same room path join the same game).

## Art and audio

For game art, spritesheets, PBR textures, 3D models, and normalized audio, use
the sibling **`pbr-3d-assets`** skill alongside `references/game-design-system.md`:

- Read `references/game-design-system.md` FIRST — it settles the game profile,
  the core loop, and the `design/assets.csv` asset manifest.
- Then follow `pbr-3d-assets` references for asset production:
  - Sprites, backgrounds, UI & STYLE FORMULA: `pbr-3d-assets/references/game-stylization.md`
  - Spritesheets / 2D animation: `pbr-3d-assets/references/game-2d-animation.md`
  - Tiles, walls, ground, PBR maps: `pbr-3d-assets/references/game-textures.md`
  - 3D models & rigged GLB animation: `pbr-3d-assets/references/game-3d-animation.md`
  - Non-humanoid procedural rigs: `pbr-3d-assets/references/game-procedural-animation.md`
  - Music, SFX, voice: `pbr-3d-assets/references/game-audio.md`

Assets land in `public/assets/`; keep `design/assets.csv` beside them so the
manifest travels with the game.

## Single-player is fine

Nothing forces multiplayer. Setting `meta: { minPlayers: 1, maxPlayers: 1 }`
gives a single-player game that still gets Durable Object persistence, leaderboards
in D1, and edge deployment via `wrangler deploy`.
