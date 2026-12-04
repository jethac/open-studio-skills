# SEO

## Meta tags & OG

Ensure placeholder meta (`<App Title>`, generic descriptions) NEVER reaches production. Every deploy must have real, keyword-targeted meta tags.

### Global Meta in `__root.tsx`

Set these in the root route's `head()` function. They apply site-wide and are overridden per-route where needed.

```tsx
export const Route = createRootRouteWithContext()({
  head: () => ({
    meta: [
      { charSet: 'utf-8' },
      { name: 'viewport', content: 'width=device-width, initial-scale=1' },
      { title: 'Northwind Field — Botanical Archive & Studio' },
      { name: 'description', content: 'Northwind Field documents alpine flora and builds editorial digital monographs. Based in Portland, working worldwide.' },
      { name: 'author', content: 'Northwind Field' },
      { name: 'theme-color', content: '#0A0A0A' },
      { name: 'robots', content: 'index, follow, max-image-preview:large' },
      { property: 'og:type', content: 'website' },
      { property: 'og:site_name', content: 'Northwind Field' },
      { property: 'og:locale', content: 'en_US' },
      { name: 'twitter:card', content: 'summary_large_image' },
    ],
  }),
  // ...
});
```

### Per-Route Meta in Page `head()`

Each page route overrides title, description, and OG tags. This goes in the route definition, not the component.

```tsx
import { createFileRoute } from '@tanstack/react-router';

export const Route = createFileRoute('/services')({
  head: () => ({
    meta: [
      { title: 'Services — Northwind Field' },
      { name: 'description', content: 'Field cataloging, botanical illustration, and archival print design.' },
      { property: 'og:title', content: 'Services — Northwind Field' },
      { property: 'og:description', content: 'Field cataloging, botanical illustration, and archival print design.' },
      { property: 'og:url', content: 'https://example.com/services' },
      { property: 'og:image', content: 'https://example.com/og-services.png' },
      { name: 'twitter:title', content: 'Services — Northwind Field' },
      { name: 'twitter:description', content: 'Field cataloging, botanical illustration, and archival print design.' },
    ],
    links: [
      { rel: 'canonical', href: 'https://example.com/services' },
    ],
  }),
  component: ServicesPage,
});
```

### Title Formula

- **Homepage:** `[Brand] - [Tagline]` (or `|` separator — avoid em-dashes in rendered UI copy if your design rubric bans them)
- **Subpages:** `[Page] - [Brand]`

Keep titles under 60 characters. The brand always appears.

### Description Rules

- 150-160 characters max. Google truncates beyond that.
- Primary keyword in the first 100 characters.
- Write for humans — it shows in search result snippets.

### Canonical URL Pattern

Use the site's canonical production origin (`https://<domain>/<path>` or `https://<worker>.<subdomain>.workers.dev/<path>`):
- No trailing slash (except `/`).
- No query params or fragments.

### Robots Directive

| Page type | `robots` value |
|---|---|
| Public pages (homepage, services, about, blog) | `index, follow, max-image-preview:large` |
| Auth pages, admin, dashboard | `noindex, nofollow` |
| Legal (privacy, terms) | `index, nofollow` |

Set the default in `__root.tsx`. Override per-route for protected pages.

### Deriving Values from Intake

| Intake field | Meta target |
|---|---|
| Brand / business name | `title` (brand part), `og:site_name`, `author` |
| Purpose / tagline | `title` (tagline part), homepage `description` |
| Primary service / product | Subpage `description` seed |
| Brand color | `theme-color` |
| Logo / hero image | `og:image` (1200×630) |

### Pitfalls

1. **Duplicate titles across routes.** Every page needs a unique `title` and `description`.
2. **Missing `og:image`.** Use a 1200×630 image minimum with an absolute `https://` URL.
3. **Placeholder text in production.** Grep for `App Title`, `MyApp`, or `Lorem` before deploy.
4. **Description too short or generic.** "Welcome to our website" is not a description.
5. **Canonical mismatch.** The canonical URL in `head()` must match the live deployed URL.

---

## Technical SEO

Server routes, headers, and performance patterns for TanStack Start on Cloudflare Workers.

### robots.txt Server Route

Create `src/routes/robots.txt.ts`:

```ts
import { createFileRoute } from '@tanstack/react-router';

export const Route = createFileRoute('/robots.txt')({
  server: {
    handlers: {
      GET: async ({ request }) => {
        const origin = new URL(request.url).origin;
        const body = [
          'User-agent: *',
          'Allow: /',
          '',
          `Sitemap: ${origin}/sitemap.xml`,
        ].join('\n');

        return new Response(body, {
          status: 200,
          headers: { 'Content-Type': 'text/plain' },
        });
      },
    },
  },
});
```

Origin is derived from the request so it works across `localhost`, `*.workers.dev`, and custom domains automatically.

### sitemap.xml Server Route

Create `src/routes/sitemap.xml.ts`:

```ts
import { createFileRoute } from '@tanstack/react-router';

const ROUTES = [
  { path: '/', priority: '1.0', changefreq: 'weekly' },
  { path: '/services', priority: '0.8', changefreq: 'monthly' },
  { path: '/about', priority: '0.6', changefreq: 'monthly' },
  { path: '/contact', priority: '0.6', changefreq: 'monthly' },
];

export const Route = createFileRoute('/sitemap.xml')({
  server: {
    handlers: {
      GET: async ({ request }) => {
        const origin = new URL(request.url).origin;
        const today = new Date().toISOString().split('T')[0];

        const urls = ROUTES.map(
          (r) => `  <url>
    <loc>${origin}${r.path === '/' ? '' : r.path}</loc>
    <lastmod>${today}</lastmod>
    <changefreq>${r.changefreq}</changefreq>
    <priority>${r.priority}</priority>
  </url>`
        ).join('\n');

        const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls}
</urlset>`;

        return new Response(xml, {
          status: 200,
          headers: { 'Content-Type': 'application/xml' },
        });
      },
    },
  },
});
```

Update `ROUTES` whenever adding pages.

### Security Headers + Trailing Slash Normalization in `server.ts`

Import `applySecurityHeaders()` from `./lib/security-headers.server` in `src/server.ts` and wrap every response (including redirects and error responses):

```ts
import { applySecurityHeaders } from './lib/security-headers.server';

export default {
  async fetch(request: Request, env: Env, ctx: ExecutionContext) {
    try {
      const url = new URL(request.url);
      if (url.pathname !== '/' && url.pathname.endsWith('/')) {
        url.pathname = url.pathname.slice(0, -1);
        return applySecurityHeaders(Response.redirect(url.toString(), 301));
      }
      const response = await handler.fetch(request, env, ctx);
      return applySecurityHeaders(response);
    } catch (error) {
      return applySecurityHeaders(new Response('Internal Server Error', { status: 500 }));
    }
  },
};
```

### Performance Hints in `__root.tsx`

Add `preconnect` hints in the root route's `head()` for external font CDNs before stylesheet links:

```tsx
head: () => ({
  links: [
    { rel: 'preconnect', href: 'https://fonts.googleapis.com' },
    { rel: 'preconnect', href: 'https://fonts.gstatic.com', crossOrigin: 'anonymous' },
  ],
  meta: [
    // ...
  ],
}),
```

### Cloudflare Edge Advantage

Cloudflare Workers with TanStack Start SSR delivers HTML rendered at the edge on the initial request:
- Sub-100ms TTFB globally without client-only hydration delays for crawlers.
- Automatic edge HTTPS, HTTP/2, and HTTP/3.
- Keep primary data fetching in route `loader()` functions so critical content arrives in the SSR HTML response.

---

## Schema markup

Structured data (JSON-LD) enables rich results and knowledge graph extraction.

### Schema Type Decision Matrix

| Site type | Schema types to apply |
|---|---|
| Agency / studio / company | `Organization` + `ProfessionalService` + `WebSite` |
| Product / e-commerce | `Product` + `Organization` + `WebSite` |
| SaaS / app | `SoftwareApplication` + `Organization` + `WebSite` |
| Local business | `LocalBusiness` + `WebSite` |
| Blog / content site | `Article` or `BlogPosting` + `WebSite` |
| Any site | `WebSite` (always include) |
| Page has FAQ section | Add `FAQPage` to the above |

### Reusable Component

Create `src/components/StructuredData.tsx`:

```tsx
export function StructuredData({ json }: { json: string }) {
  return (
    <script
      type="application/ld+json"
      dangerouslySetInnerHTML={{ __html: json }}
    />
  );
}
```

Define schema objects as module-level constants (`JSON.stringify(...)`) so serialization runs once at import time, and ensure every `url`, `logo`, and `image` field uses an absolute `https://` URL matching visible page content.

---

## Entity SEO & GEO / content

### Entity & NAP Consistency
- Keep Name, Address, Phone, and primary entity description identical across JSON-LD (`@graph` with `@id` cross-references like `/#org`, `/#founder`, `/#website`), visible footer/contact sections, and `sameAs` links.
- Never put claims in JSON-LD that visitors cannot see on the page.

### 7 GEO Principles (AI Search Citation Readiness)
1. **Direct Answer Structure:** Lead every section with a standalone factual sentence ("X is Y. It works by Z."), not a generic buildup.
2. **Entity Clarity:** Name and categorize the primary entity within the first 100 words.
3. **Factual Specificity:** Use concrete, verifiable numbers/specs rather than vague marketing adjectives.
4. **Schema-Content Alignment:** JSON-LD descriptions and FAQs must match visible text word-for-word in meaning.
5. **FAQ Sections:** Use `<details><summary>` Q&A pairs (1-3 sentence answers) backed by `FAQPage` JSON-LD.
6. **Citation-Friendly Headings:** Write descriptive H2/H3 headings matching real queries (e.g., "How Cold-Brew Extraction Preserves Aromatics" instead of "Our Process").
7. **Topical Authority:** Consistent entity naming and descriptive internal anchor text.

---

## Audit {#audit}

Run this 10-point audit across `src/routes/` before running `wrangler deploy`. Fix every FAIL before deploying:

1. **Heading hierarchy:** Exactly one `<h1>` per page; no skipped heading levels (`h1` → `h3`).
2. **Image alt text:** Every `<img>` has a descriptive `alt` (or `alt=""` + `role="presentation"` if purely decorative).
3. **Link text quality:** No "click here", "read more", "learn more".
4. **Content-to-code ratio:** Public content pages should have ≥200 words of visible text (WARN <200, FAIL <50 on marketing/content routes).
5. **Keyword alignment:** Primary keyword appears in `<title>`, `<h1>`, first paragraph, and `<meta name="description">`.
6. **Mobile readability:** Viewport meta present; body text ≥16px; line-height ≥1.5; WCAG AA contrast.
7. **Keyboard navigation:** Every interactive element is focusable (`<button>`, `<a>`, or `role="button"` + `tabIndex={0}` + `onKeyDown`) with visible `:focus-visible` outlines.
8. **Fragment integrity:** Every `href="#..."` matches a real `id` in the rendered DOM.
9. **Form accessibility:** Every `<input>`/`<select>`/`<textarea>` has an associated `<label>` (`htmlFor`/`id`) or `aria-label`, plus `required` and `aria-describedby` for errors.
10. **Social preview:** `<meta property="og:title">`, `og:description`, absolute `https://` `og:image`, and `twitter:card` present.
