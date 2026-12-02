# Credits

Everything in this repo is original to World of Myo unless listed below.

## Original work

- **Game code, models and world.** Every creature, building, tree and prop is built in code from simple shapes at runtime. There are no 3D model files.
- **Music and sound effects.** Generated live in the browser with the Web Audio API. There are no audio files.
- **Voices.** NPC speech uses the browser's built-in speech synthesis (the player's own system voices). No voice clips ship with the game.
- **Images.** Logos, icons and the screenshots in `site/assets/` were made for this project. The screenshots are captures of the game itself.
- **Icons in the game UI.** Emoji, drawn by the player's system emoji font. No emoji image files ship with the game.
- **Blender scripts** in `tools/art/`. Original.

## Third-party assets

| Asset | Where | Source | License |
|---|---|---|---|
| Nunito font | `site/assets/fonts/nunito.woff2`, and loaded from Google Fonts in the game | The Nunito Project Authors | SIL Open Font License 1.1 (`site/assets/fonts/OFL.txt`) |
| Bagel Fat One font | `site/assets/fonts/bagelfatone-400.woff2`, and loaded from Google Fonts in the game | The Bagel Fat Project Authors | SIL Open Font License 1.1 (`site/assets/fonts/OFL.txt`) |
| Cormorant Garamond font | `site/assets/fonts/cormorant-italic.woff2`, and loaded from Google Fonts in the game | The Cormorant Project Authors | SIL Open Font License 1.1 (`site/assets/fonts/OFL.txt`) |
| Grandstander font | Loaded from Google Fonts in the game (not stored in this repo) | The Grandstander Project Authors | SIL Open Font License 1.1 |
| three.js r160 | Loaded from the jsDelivr CDN (not stored in this repo) | three.js authors | MIT |

## Tools used during development

These made art or code but do not ship with the game.

- Blender (`bpy`), GPL. Used by the scripts in `tools/art/`. The scripts themselves are MIT.
- Cloudflare Workers and Wrangler, for hosting.
