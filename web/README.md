# Mamadachi web

The Mamadachi website. For now that's the landing page: what Mamadachi is, a working demo of the device, and a waitlist. The dashboard and the device API will be rebuilt in this same app.

The first version of those, in Python, is in this repo's first commit (`git show d18b266:web/README.md`). Its README describes the device's sync protocol, and its tests cover the rules worth keeping.

Built with [Astro](https://astro.build). The pages are plain HTML made ahead of time, with two small scripts (the demo and the signup form). One server function, `src/pages/api/waitlist.ts`, saves signups.

The research behind it is in [RESEARCH.md](RESEARCH.md).

## Run it

```sh
npm install
npm run dev      # http://localhost:4321
npm test         # the demo's rules and the email check
npm run build    # what Vercel runs
```

In `npm run dev`, signups are printed in the terminal unless you fill in `.env` (copy `.env.example`).

## Put it on Vercel

1. Import `imbas-technologies/mamadachi` from GitHub.
2. Set **Root Directory** to `web`. `vercel.json` tells it to use Astro.
3. The database is the Supabase project "Mamadachi" (`hpbnmickihhflwunpizf`). `supabase/migrations` has already been applied to it.
4. In Vercel, set `SUPABASE_URL` and `SUPABASE_SECRET_KEY`, and `SITE_URL` once there's a domain. Redeploy after changing any of them.
5. Sign up once on the live page and check that the row is in the `waitlist` table.

Without step 4 the page works, but signing up shows an error rather than losing the address.

## Where things are

| To change | Edit |
|---|---|
| Words, table, development banner | `src/pages/index.astro` |
| Title, description, FAQ | `src/data/site.mjs`, `src/data/faq.mjs` |
| robots.txt, sitemap, llms.txt, favicon | `public/` |
| Colours and layout | `src/styles/site.css` |
| Buttons and their order | `src/lib/events.mjs` |
| What the demo screen says | `src/lib/demo.mjs`, `src/components/Demo.astro` |
| The device | `src/components/Shell.astro` and `Demo.astro`. Rendered by `tools/bag/device.py` (`shell`, `keys` or `back`, then a file name, 750 and 96) from the enclosure's CAD parts, which go in `tools/bag/egg/` as STL files; they come from `mechanical/enclosure-v0.3-egg` in the old Mamadachi folder |
| The bag | `src/components/Bag.astro`. The pictures come from a 3D model in `tools/bag`: `tex.py`, then `bag.py bag\|dangle\|shadow out.png 1.15 128` (needs `pip install bpy`), `pack.py` cuts them to size, and `swing.py` makes the movement |
| The leaves | `src/components/Leaves.astro`; their colours, the moon and the sway are in `site.css` |
| Dashboard preview | `src/components/Dashboard.astro`; made-up data in `src/data/sample-week.json` |
| Share picture | `public/share.png`, a 1200 x 630 screenshot of the device, leaves and headline |

## Before launch

- [ ] Replace the drawing with photos or a video of a real one.
- [ ] Remove the "still in development" banner, and update the first two answers in Questions.
- [ ] Decide price, subscription and battery life, and answer them in Questions.
- [ ] Review the draft privacy page, then remove its draft label and `noindex`.
- [ ] Rate-limit the signup function (Vercel Firewall) and decide whether to confirm addresses by email.
