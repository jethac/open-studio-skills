# Security

## Threat model

### When to Load

When the site has auth, user data, or storage bindings (`d1_databases`, `r2_buckets`, `kv_namespaces`, `durable_objects`), `createServerFn` calls that write or mutate data, or session/API routes.

**Skip** full threat modeling for purely static landing pages, portfolios, and brochure sites with no user-submitted data (still apply Worker Hardening headers + Web Audit XSS checks).

---

### Trust Boundaries

Map these boundaries for every website with data. Each boundary is a point where input trust level changes.

#### Browser → Worker (untrusted → trusted)

All data crossing this boundary is attacker-controlled:
- URL path and query parameters
- Request headers (including cookies, but cookies are tamper-resistant if `HttpOnly`)
- Form submissions and JSON request bodies
- File uploads

Every `createServerFn`, page loader, and API route handler sits on this boundary. Inputs must be validated.

#### Worker → D1/R2/KV (trusted → trusted)

Both run in the same Cloudflare environment. The channel is trusted, but SQL injection is still possible if queries use string concatenation instead of parameterized `.bind()`. R2 key construction from user input can cause path traversal.

#### Worker → External API (trusted → semi-trusted)

Outbound `fetch()` from server functions. Risks:
- SSRF if the URL comes from user input
- Response injection if the external API is compromised
- Secret leakage if auth headers are sent to the wrong host

Validate outbound URLs. Validate response shapes before trusting them.

#### Auth Routes → Public Routes (access control boundary)

Routes that require authentication vs. routes that are public. Map which is which. Every protected route must verify session before rendering or returning data. A missing check on one route is the most common access control bug.

---

### Entry Point Inventory

Enumerate every entry point before analyzing threats. Build this list by scanning the codebase.

#### Page Routes (`src/routes/**`)

For each route file, record:
- Path pattern (e.g., `/dashboard`, `/settings/$userId`)
- Auth required: yes/no
- Data loaded: what server functions or loaders run
- Writable: does the page submit forms or call mutation server functions

#### Server Functions (`createServerFn`)

For each server function, record:
- Name and location
- HTTP method (GET/POST)
- Input shape (what data it accepts from the client)
- Data accessed (which D1 tables, R2 buckets, KV namespaces)
- Auth check: present/absent

#### API Routes (`src/routes/api/**`)

For each API route, record:
- Path and HTTP methods handled
- Auth check: present/absent
- Input sources (body, query params, path params)
- Response data (what it returns, any sensitive fields)

#### File Upload Surfaces

- R2 write operations (where file data comes from, size limits, type validation)
- Form file inputs (which pages accept file uploads)
- Filename/key construction (is user input used in R2 keys?)

#### Webhook/Callback Endpoints

- External services that call back into the website (payment processors, OAuth providers, etc.)
- Signature verification on incoming webhooks
- Idempotency handling (replayed webhooks should not duplicate side effects)

---

### Asset Classification

| Asset | Location | Sensitivity | Protection |
|-------|----------|-------------|------------|
| User credentials (passwords) | D1 | Critical | Hashed (PBKDF2/scrypt/argon2), never logged, never returned to client |
| Session tokens | Cookie | Critical | `HttpOnly; Secure; SameSite=Strict`, rotated on login |
| PII (email, name, etc.) | D1 | High | Access-controlled by user ID, not in client bundle |
| Uploaded files | R2 | Medium-High | Access-controlled, validated MIME/size, sanitized filenames |
| Application data (posts, etc.) | D1 | Medium | Access-controlled per ownership or visibility settings |
| R2 objects (public assets) | R2 | Low | Public by design, no sensitive content |
| KV cache entries | KV | Low-Medium | May contain derived data; TTL-bounded; no secrets as values |
| API keys (external services) | Worker Secrets | Critical | Never in code/wrangler.jsonc, injected via `wrangler secret put` into `env`, never logged |

---

### Attacker Model

#### Anonymous Internet User

**Capabilities:**
- Reach all public routes and API endpoints
- Submit arbitrary form data, JSON bodies, file uploads
- Craft malicious URLs (XSS payloads in query params, path traversal)
- Replay and tamper with requests (no CSRF token = no protection on state changes)
- Enumerate routes and server functions by observing client JavaScript

**Goals:** Access other users' data, inject content, abuse server resources, exfiltrate secrets.

#### Authenticated User

**Capabilities:**
- Everything anonymous users can do, plus valid session
- Access own data and attempt to access other users' data (IDOR)
- Attempt privilege escalation (modify role claims, access admin routes)
- Abuse rate-unlimited endpoints (spam, resource exhaustion)

**Goals:** Read/modify other users' data, escalate to admin, abuse platform resources.

#### What Attackers CANNOT Do

These are platform guarantees — do not model threats against them:

- **Access Worker internals at runtime.** V8 isolates provide memory isolation between requests and between Workers. An attacker cannot read another request's memory.
- **Intercept Worker-to-binding traffic.** D1, R2, KV communication happens in-process or over Cloudflare's internal network.
- **Read Cloudflare Secrets.** Secrets set via `wrangler secret put` are injected at runtime into `env`. They are not in the git repo or client bundle.
- **Bypass Cloudflare edge security.** HTTPS termination, DDoS mitigation, and TLS happen before traffic reaches the Worker.

---

### Common Threat Patterns for the Stack

#### 1. IDOR via Predictable Resource IDs

**Attack:** User changes `/api/notes/123` to `/api/notes/124` to read another user's note. Sequential integer IDs are trivially enumerable.

**Mitigation:** Always filter by authenticated user ID in D1 queries.

```ts
// VULNERABLE
env.DB.prepare('SELECT * FROM notes WHERE id = ?').bind(noteId).first();

// SAFE
env.DB.prepare('SELECT * FROM notes WHERE id = ? AND user_id = ?').bind(noteId, session.userId).first();
```

Using UUIDs as IDs adds defense-in-depth but does NOT replace access control checks.

#### 2. Server Function Input Manipulation

**Attack:** Client sends unexpected shape to `createServerFn` — extra fields, wrong types, oversized strings, negative numbers, SQL fragments.

**Mitigation:** Validate every input field before processing.

```ts
import { z } from 'zod';
import { env } from 'cloudflare:workers';

const CreateNoteSchema = z.object({
  title: z.string().min(1).max(200),
  body: z.string().max(10000),
});

const createNote = createServerFn({ method: 'POST' })
  .validator((data: unknown) => CreateNoteSchema.parse(data))
  .handler(async ({ data, request }) => {
    const session = await getSession(request);
    if (!session) throw new Error('Unauthorized');
    await env.DB.prepare('INSERT INTO notes (id, user_id, title, body) VALUES (?, ?, ?, ?)')
      .bind(crypto.randomUUID(), session.userId, data.title, data.body).run();
  });
```

#### 3. Test Data Contamination (Live D1)

**Attack:** If pointing directly at production D1, test data created while debugging lands in production tables, and destructive test queries modify real user data.

**Mitigation:**
- Test locally with `npx wrangler dev` (local Miniflare D1/R2/KV) or a separate staging Worker environment (`--env staging`).
- If seeding test rows, tag them explicitly (e.g. an `is_test` column) and clean them up.
- Never run destructive migrations, `DROP`, `UPDATE`, or backfills on production D1 without explicit approval.

#### 4. Privilege Escalation via Client State

**Attack:** Client stores `role: 'admin'` in localStorage or sends `{ role: 'admin' }` in a server function call. Server trusts the client-provided role.

**Mitigation:** Never trust client-sent roles, permissions, or user IDs for authorization decisions.

```ts
// VULNERABLE -- role from client
const { role } = data;
if (role === 'admin') return getAdminData();

// SAFE -- role from server session + D1
const session = await getSession(request);
const user = await env.DB.prepare('SELECT role FROM users WHERE id = ?').bind(session.userId).first();
if (user?.role === 'admin') return getAdminData();
```

#### 5. SSRF via Server Function

**Attack:** Server function accepts a URL from the client and fetches it. Attacker provides `http://169.254.169.254/latest/meta-data/` (cloud metadata), `http://localhost:8787/internal-api`, or internal network addresses.

**Mitigation:**

```ts
const ALLOWED_HOSTS = new Set(['api.example.com', 'cdn.example.com']);

function validateUrl(input: string): URL {
  const url = new URL(input);
  if (!['https:'].includes(url.protocol)) throw new Error('HTTPS only');
  if (!ALLOWED_HOSTS.has(url.hostname)) throw new Error('Host not allowed');
  if (/^(127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|169\.254\.)/.test(url.hostname)) {
    throw new Error('Private IP blocked');
  }
  return url;
}
```

#### 6. Webhook Replay / Forgery

**Attack:** Attacker sends forged webhook payloads to callback endpoints, or replays legitimate webhooks to duplicate side effects (double payment credits, duplicate notifications).

**Mitigation:**
- Verify webhook signatures using `crypto.subtle.timingSafeEqual()` (see Worker Hardening rule 4).
- Track processed webhook IDs in D1/KV to enforce idempotency.
- Reject webhooks with timestamps older than 5 minutes.

---

### Pitfalls

1. **Don't threat-model brochure sites.** A static landing page with no auth, no database, and no user input has no meaningful attack surface beyond XSS (covered by Web Audit). Skip threat modeling for these.
2. **Don't confuse authentication with authorization.** A user being logged in (authenticated) does not mean they can access any resource (authorized). IDOR is an authorization bug, not an authentication bug. Check both.
3. **Don't skip the entry point inventory.** Jumping straight to threat patterns without enumerating entry points misses the routes and server functions unique to the website.

---

## Worker hardening

### When to Load

Every Cloudflare Worker build. These are hard constraints of the Workers runtime, not optional best practices. Violating them causes data leaks, request cross-contamination, or runtime crashes.

---

### Hard Rules

#### 1. No Global Mutable State

Module-level variables persist across requests in the same V8 isolate. A `let` at module scope is shared by every concurrent request hitting that isolate.

```ts
// BAD -- leaks between requests
let currentUser: User | null = null;

export default {
  async fetch(request: Request) {
    currentUser = await getUser(request); // overwrites for ALL concurrent requests
    return handleRequest();
  }
};
```

```ts
// GOOD -- request-scoped data flows through params
export default {
  async fetch(request: Request, env: Env, ctx: ExecutionContext) {
    const user = await getUser(request);
    return handleRequest(user, env);
  }
};
```

Module-level `const` for static config (strings, frozen objects) is fine. Any `let` or mutable object at module scope is a bug. React context resets per SSR render and is safe for per-request data.

#### 2. Cryptographic Randomness Only

`Math.random()` is not a CSPRNG. In Workers, its output may be predictable across requests in the same isolate.

```ts
// BAD
const sessionId = `sess_${Math.random().toString(36)}`;

// GOOD
const sessionId = crypto.randomUUID();

// GOOD -- for raw bytes (tokens, nonces)
const token = new Uint8Array(32);
crypto.getRandomValues(token);
```

`Math.random()` is acceptable only in client-side UI code (animations, layout jitter). Flag any server-side usage.

#### 3. No Hardcoded Secrets

Never put API keys, tokens, passwords, or connection strings in source code or `wrangler.jsonc`.

```ts
// BAD
const API_KEY = "sk-proj-abc123...";

// GOOD -- set via `npx wrangler secret put API_KEY` (and `.dev.vars` locally, gitignored)
// Access SERVER-SIDE via `env.API_KEY` (from `cloudflare:workers` or fetch `env` arg)
```

#### 4. Timing-Safe Secret Comparison

String `===` leaks secret length via timing side-channels. Use `crypto.subtle.timingSafeEqual()` for any secret, token, or API key comparison.

```ts
async function safeCompare(a: string, b: string): Promise<boolean> {
  const encoder = new TextEncoder();
  const aBuf = encoder.encode(a);
  const bBuf = encoder.encode(b);
  if (aBuf.byteLength !== bBuf.byteLength) return false;
  return crypto.subtle.timingSafeEqual(aBuf, bBuf);
}

// Usage in a webhook handler
const signature = request.headers.get('X-Webhook-Signature') ?? '';
if (!(await safeCompare(signature, env.WEBHOOK_SECRET))) {
  return new Response('Forbidden', { status: 403 });
}
```

#### 5. Stream Large Payloads

Workers have a 128 MB memory limit. `await response.text()` or `await response.json()` buffers the entire body into memory. On unbounded external responses this causes OOM crashes.

```ts
// BAD -- buffers entire response
const data = await fetch(externalUrl).then(r => r.text());

// GOOD -- stream through
const upstream = await fetch(externalUrl);
return new Response(upstream.body, {
  headers: { 'Content-Type': upstream.headers.get('Content-Type') ?? 'application/octet-stream' },
});
```

#### 6. Handle Every Promise

Every `Promise` must be `await`ed, `return`ed, or passed to `ctx.waitUntil()`. Floating promises silently swallow errors, may execute after the response is sent, and can leak data into subsequent requests.

```ts
// BAD -- fire-and-forget
logAnalytics(event); // returns Promise, nobody awaits it

// GOOD -- defer non-critical work
ctx.waitUntil(logAnalytics(event));

// GOOD -- critical work
await saveToDatabase(record);
```

#### 7. No `passThroughOnException()`

This Cloudflare API forwards the original request to origin when the Worker throws, bypassing all security logic (auth checks, rate limiting, header injection). Always use explicit `try/catch` error handling.

#### 8. Security Headers on Every Response

Security headers should live in one canonical helper (`src/lib/security-headers.server.ts`). Import `applySecurityHeaders()` in `src/server.ts` and wrap every response leaving the Worker — including redirects and error responses.

```ts
export function applySecurityHeaders(response: Response): Response {
  const headers = new Headers(response.headers);
  headers.set(
    'Content-Security-Policy',
    "default-src 'self'; " +
      "script-src 'self' 'unsafe-inline'; " +
      "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; " +
      "font-src 'self' https://fonts.gstatic.com; " +
      "img-src 'self' data: https:; " +
      "media-src 'self' blob: https:; " +
      "connect-src 'self' https:; " +
      "frame-ancestors 'self'; " +
      "base-uri 'self'; form-action 'self'",
  );
  headers.set('Strict-Transport-Security', 'max-age=63072000; includeSubDomains; preload');
  headers.set('X-Content-Type-Options', 'nosniff');
  headers.set('X-Frame-Options', 'SAMEORIGIN');
  headers.set('Referrer-Policy', 'strict-origin-when-cross-origin');
  headers.set('Permissions-Policy', 'camera=(), microphone=(), geolocation=()');
  return new Response(response.body, {
    status: response.status,
    statusText: response.statusText,
    headers,
  });
}
```

Note: `media-src` includes `blob:` so scroll-scrub Blob video URLs work cleanly. If embedding the site inside an editor preview iframe on another origin, adjust `frame-ancestors` and omit `X-Frame-Options` for that specific preview origin.

#### 9. Validate Server Function Inputs

`createServerFn` code runs server-only, but its inputs arrive from the client over the network. Always validate with `zod` or explicit `.validator(...)` checks.

#### 10. No Secrets in React Props

React component props serialize into the client HTML during SSR. Never pass `env` bindings, tokens, or sensitive DB columns as props — fetch only safe derived data in server functions.

#### 11. Cookie Security

Custom cookies set in server routes or API handlers must use `HttpOnly; Secure; SameSite=Strict; Path=/` (use `SameSite=Lax` for OAuth redirect flows).

#### 12. CORS Only When Needed

Workers don't add CORS headers by default. Only add `Access-Control-Allow-Origin` for specific allowlisted origins on `/api/*` routes consumed by external clients.

---

### Anti-Patterns to Flag

| Pattern | Risk | Fix |
|---------|------|-----|
| `Math.random()` for IDs/tokens | Predictable values, session hijacking | `crypto.randomUUID()` or `crypto.getRandomValues()` |
| `let x = ...` at module scope | Cross-request data leakage | Move to function params or request-scoped context |
| `await response.text()` on external fetch | OOM crash on large response | Stream with `Response(upstream.body)` |
| Hardcoded string resembling a key (`sk-`, `ghp_`, `Bearer`) | Secret in source code / git history | `wrangler secret put` + `env.SECRET_NAME` server-side |
| `===` comparing secrets/tokens | Timing side-channel leaks secret | `crypto.subtle.timingSafeEqual()` |
| `ctx.passThroughOnException()` | Bypasses all Worker security on error | `try/catch` with explicit error response |
| Missing `await` on async call | Silent error loss, data leak | `await`, `return`, or `ctx.waitUntil()` |
| Secret value in JSX prop `<Comp token={env.KEY}>` | Secret in client HTML source | Fetch in server function, return only safe data |
| `Access-Control-Allow-Origin: *` | Any origin reads responses | Allowlist specific origins or omit CORS |
| `eval()` / `new Function()` | Arbitrary code execution | Remove; use static logic or JSON parsing |

---

## Web audit (Pre-deploy)

Run alongside the SEO audit (`references/seo.md#audit`) before running `wrangler deploy`.

### Precedent Rules

1. **React JSX auto-escapes by default.** `<p>{userInput}</p>` is safe.
2. **`dangerouslySetInnerHTML` IS a real risk.** Flag unless hardcoded or sanitized via DOMPurify.
3. **Environment variables are trusted input.** `env.VARIABLE` set at deploy time is trusted.
4. **UUIDs are unguessable.** Do not flag UUID resource IDs alone as enumerable IDOR (still verify auth/ownership).
5. **Test, example, and dev-only config files** (`*.test.ts`, `.example`, `Dockerfile`) are excluded from production bundle checks.

### OWASP Top 10 Checklist

- **A01 Broken Access Control:** Every `createServerFn` / `/api/*` route / private loader reading or mutating user data verifies session + ownership (`AND user_id = ?`).
- **A02 Cryptographic Failures:** No hardcoded secrets, no server-side `Math.random()` for security values, no PII/secrets in SSR props.
- **A03 Injection:** Every D1 query uses `.bind(?)` parameterized bindings; no unsanitized `dangerouslySetInnerHTML`; no `javascript:` `href` injection; no `eval()`.
- **A04 Insecure Design:** No fail-open secret defaults (`|| 'changeme'`), rate limiting on public write APIs, server-derived roles.
- **A05 Security Misconfiguration:** `applySecurityHeaders()` on every response, no `*` CORS with credentials, no stack traces leaked in HTTP responses, no production `.map` leaks.
- **A06 Vulnerable Components:** Run `npm audit` / `pnpm audit` / `bun audit`.
- **A07 Authentication Failures:** Session rotation on login, origin checks on state-changing routes, session expiration (`Max-Age`/`Expires`), hashed passwords (PBKDF2/scrypt/argon2).
- **A08 Data Integrity Failures:** MIME/magic-byte & size validation on R2 uploads, sanitized R2 object keys (strip `../` and null bytes).
- **A09 Logging Failures:** No passwords, tokens, full auth bodies, or PII logged via `console.log`.
- **A10 SSRF:** Outbound fetches from user URLs restricted to HTTPS + host allowlist + private IP blocking.

Any **FAIL** blocks `wrangler deploy`.
