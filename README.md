# World of Myo

A cozy fantasy RPG you play free in your browser. Explore the Vale as a Myo, collect glorps, team up with friends, chase starfalls and take on storm bosses. Everything runs in one web page: no download and no account.

**Play it:** https://worldofmyo.com/play/

World of Myo was inspired by my brilliant niece. At age 10, she wrote a novel of more than 50 pages, and she wanted it to be a game she could play. This is that game.

## Run it locally

You need Node.js 18 or newer.

```sh
npm install
cp .dev.vars.example .dev.vars   # then set ADMIN_KEY to a long random string
npm run dev
```

Open http://localhost:8787/play/ to play. The landing page is at http://localhost:8787/.

`npm run dev` uses `wrangler.dev.toml`, which is the production config without the custom domains and with local Durable Object migrations. Multiplayer, the auction house and the shared world clock all run locally too.

## Deploy

Deploying needs a Cloudflare account with Workers enabled.

1. Copy `.env.example` to `.env` and fill in `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`. Use a token made from the "Edit Cloudflare Workers" template, and never commit `.env`.
2. Set the admin key as a Worker secret (at least 24 random characters):
   ```sh
   npx wrangler secret put ADMIN_KEY
   ```
3. Change the `routes` in `wrangler.toml` to your own domains, or remove them to use a `workers.dev` URL.
4. Deploy:
   ```sh
   npm run deploy
   ```

On a brand-new Cloudflare account, the first deploy also needs a `[[migrations]]` block that creates the Durable Object classes. Copy it from `wrangler.dev.toml`.

### Admin route

`/mp/ah/roster` lists saved characters. It needs the admin key in a header:

```sh
curl -H "Authorization: Bearer $ADMIN_KEY" https://worldofmyo.com/mp/ah/roster
```

To delete a character's data, send a POST with a JSON body: `{"del": "<owner id>"}`. Without a valid key the route returns 403, and if no `ADMIN_KEY` secret is set the route is turned off.

## What's in the repo

| Path | What it is |
|---|---|
| `site/` | Static files served by the Worker: landing pages, the world map and `site/play/index.html`, which is the whole game in one file (three.js r160 from a CDN) |
| `worker/worker.js` | The Cloudflare Worker: redirects, multiplayer rooms (`Room`), the shared world clock, weather and events (`Hub`) and the auction house and character roster (`AH`, SQLite) |
| `wrangler.toml` | Production config |
| `wrangler.dev.toml` | Local development config |
| `tools/art/` | Blender (`bpy`) scripts used to make concept renders of Myos and gear. Not needed to run the game |

Models, music and sound are all made in code at runtime, so there are no model or audio files. See [CREDITS.md](CREDITS.md) for fonts and libraries.

## Contributing

Issues and pull requests are welcome. Keep it cozy and kid-friendly: the game is played by young players.

## License

The code is under the [MIT License](LICENSE). The fonts in `site/assets/fonts/` are under the SIL Open Font License 1.1 (see `site/assets/fonts/OFL.txt`).

The MIT License covers the code. It doesn't give rights to the "World of Myo" and "Myo Myo" names or logos. Please use a different name and logo if you publish your own version.
