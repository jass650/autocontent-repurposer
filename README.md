# Lumina Studio

An 18+ AI character studio — reverse-engineered from Eromify's look and flow, rebuilt as an
**ethical, consent-safe** product: it generates **original, fictional, AI-created characters from
text prompts only**. It does **not** accept photo uploads, and does **not** depict, recreate, or
"undress" real people. That capability was deliberately not built.

## Run it
Open `index.html` directly in Chrome (double-click, or drag into a browser tab). No install, no
build, no server. Runs fully client-side.

> It must be a normal browser tab (`file://`), not a sandboxed preview — real image generation
> needs to reach the model API, which sandboxed artifact frames block.

## The core feature (really works)
Type a description → pick style / setting / mood / aspect → **Generate**. Your prompt is composed
and sent to a live text-to-image model (Pollinations, Flux/Turbo) and a **real rendered image**
comes back. Nothing is hardcoded or faked.

- Default model is **Turbo** (free tier, no key). If renders error on your network, open
  **⚙︎ Engine settings** in the studio, grab a free token at [pollinations.ai](https://pollinations.ai)
  and paste it, or switch to **Flux**.
- Every prompt is framed server-side as *original fictional character, not a real person*.

## The flow
- **Home** — hero with a live-generated featured character, feature cards, seeded community gallery.
- **Explore** — filterable gallery of seeded fictional characters (click to zoom).
- **18+ gate** — shown before entering the studio; confirms age and the no-real-people rule.
- **Studio** — the generator (prompt + presets + engine settings + daily render quota).
- **Sign in / up** — lightweight local accounts (stored in the browser).
- **My Characters** — saved renders, persisted in `localStorage`.

## Design
Dark neon identity (hot-pink → violet gradient), Space Grotesk / Inter, glass nav, card grids,
hover + loading + empty + error states, fully responsive. Single file, no dependencies beyond
Google Fonts and the image API.

## Notes
- Data (account, saved characters, quota, engine settings) lives in `localStorage` — per browser.
- Images are generated on demand, so the gallery needs an internet connection.
- For adult audiences. Fictional characters only. Not real people.
