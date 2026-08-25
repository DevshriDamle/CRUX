# CRUX Frontend

Next.js 14 (App Router) + TypeScript + Tailwind, talking to the CRUX API.

```
app/
├── page.tsx              landing — React Server Component, revalidate 300
├── layout.tsx            metadata, fonts, providers
├── auth/                 login, register, OAuth callback, password, verify
└── dashboard/
    ├── layout.tsx        auth guard, sidebar, top bar, global search
    ├── page.tsx          home — matches, teams, reputation
    ├── problems/         marketplace, detail, create, discussions
    ├── teams/[slug]/     workspace: overview, board, notes, chat, files, showcase
    ├── people/           directory and public profiles
    ├── showcase/         published projects
    ├── matches/          AI matching
    ├── profile/          own profile and profile settings
    ├── settings/         account, privacy, password
    └── admin/            analytics, reports, users, audit log

components/
├── ui/                   primitives — Button, Card, Field, Modal, States…
├── brand/                logo and mark
├── layout/               sidebar, global search, notification bell
├── problems/             cards, filters, create-team modal
├── discussions/          discussion list and composer
├── workspace/            task card, task panel, invite and review modals
├── ai/                   match cards and score chips
└── moderation/           report button

hooks/                    React Query data hooks
lib/                      api client, zustand store, formatting utils
types/                    mirrors the backend Pydantic schemas
```

## Running it

```bash
npm install
cp .env.local.example .env.local     # points at http://localhost:8000
npm run dev
```

<http://localhost:3000> — the API must be running for anything past the landing
page.

## Scripts

| Command | What |
|---------|------|
| `npm run dev` | Development server |
| `npm run build` | Production build |
| `npm run type-check` | `tsc --noEmit` |
| `npm run check-api` | Verifies all 108 API calls exist in the backend's OpenAPI schema |
| `npm run verify` | type-check + lint + build |

`check-api` is the one worth running after any backend change — it catches
renamed routes and wrong verbs, which typechecking cannot see.

## How data flows

**React Query owns server state.** Components never hold fetched data in
`useState`. Mutations invalidate exactly what they changed.

**One axios instance** (`lib/api.ts`) injects the access token and refreshes it
once on a 401, replaying the original request. A failed refresh redirects to
sign-in with `?next=` preserving the destination.

**Types mirror the API.** `types/index.ts` is the contract; every endpoint
wrapper is typed, so a schema change surfaces at compile time.

## Conventions

- `"use client"` only where interactivity or hooks are needed. The landing page
  is a server component and renders real data at build/revalidate time.
- Colour, spacing and type come from `tailwind.config.js` — no hard-coded hex
  outside it and the chart/priority maps that need inline styles.
- Errors reaching the user go through `errorMessage()`, which unwraps the API's
  error envelope into a readable sentence.
- Loading, empty and error states are components (`components/ui/States.tsx`),
  not ad-hoc markup, so every list behaves the same.

## Environment

| Variable | Purpose |
|----------|---------|
| `NEXT_PUBLIC_API_URL` | Base URL of the CRUX API, no trailing slash |
| `NEXT_PUBLIC_APP_URL` | Public URL of this app, used for metadata |

Both are inlined into the browser bundle at build time. Never put a secret in a
`NEXT_PUBLIC_*` variable, and rebuild after changing one.
