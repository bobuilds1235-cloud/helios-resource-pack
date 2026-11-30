# Helios resource pack

One universal resource pack for every Helios SMP ability. Models are
generated from code, built by GitHub Actions and published as GitHub
Releases. Every release is kept, so any earlier pack can be restored.

Minecraft 1.21.4 – 1.21.11 (pack formats 46–75). Models use the
`helios` namespace and are shown through the `item_model` component on
item displays.

## Layout

| Path | What it is |
|---|---|
| `build.py` | Builds `dist/helios_pack.zip` and `dist/manifest.json` (SHA-1, model list). |
| `helios_models/common.py` | Shared helpers: colour-swatch textures, model checks, the game's lighting formula. |
| `helios_models/<ability>.py` | One module per ability. Each defines `build(pack)`. |
| `.github/workflows/release.yml` | Builds on every change to the models and publishes a release when the pack bytes change. |
| `tools/publish.ps1` | The owner's publishing tool: pushes sources, waits for the release, points the server at it, rolls back. |

## Models

| Item model | Ability |
|---|---|
| `helios:cryo/ice_cube_0`, `_1`, `_2` | Cryo Rupture freeze: a translucent frosted ice cube at true size (1.35 × 2.3). Stage 0 is fresh, 1 has small cracks, 2 has large cracks. Its walls are two-sided, so the frozen player sees the ice from inside. |
| `helios:brittle/shard` | Cryo Brittle shard: a faceted crystal, an opaque core inside a translucent shell. |

Retired models are kept in `archive/`, which is not built, so they can be restored. `archive/rupture_crystal.py` holds the old Rupture crystal.

## Adding an ability

1. Add `helios_models/<ability>.py` with a `build(pack)` function. It calls
   `pack.add_item_model('<ability>/<name>', model)` and
   `pack.add_texture(atlas)`.
2. Run `python build.py` to check it locally.
3. Publish. The workflow releases a new `pack-<n>`.

## Notes

- Item and block models are always multiplied by the game's built-in
  directional lighting (0.4 ambient + 0.6 from two fixed lights);
  `shade: false` only affects terrain. The colour code in
  `helios_models/common.py` accounts for this.
- Model elements must stay within -16..32 units, so large models are
  stored at reduced size and scaled up by the display entity.
- The zip is built with sorted entries and fixed timestamps, so the same
  sources produce the same pack.
