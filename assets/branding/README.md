# FrameGuard Live branding

**FrameGuard Live is AI-generated software developed using OpenAI ChatGPT under TEC Team direction.** The original branding concept was generated using OpenAI image generation and approved for development use by the maintainer.

| Asset | Intended use |
|---|---|
| `frameguard-live-brand-identity-sheet.png` | Original approved concept, retained unchanged |
| `frameguard-live-primary.png` | Primary logo, transparent background |
| `frameguard-live-horizontal.png` | Compact horizontal logo, transparent background |
| `frameguard-live-primary-white.png` / `frameguard-live-horizontal-white.png` | White-background alternatives for legibility |
| `frameguard-live-app-icon.png` | 1024 × 1024 transparent PNG app icon |
| `frameguard-live.icns` | macOS multi-resolution application icon |
| `frameguard-live-icon-*.png` | Small PNG icon variants (16–512 px) |

These are raster extractions of the approved concept, not vector masters. The standalone app icon is upscaled from the original sheet. The navy wordmark is intended for light backgrounds; use the white-backed logo on dark backgrounds. Trademark clearance and public distribution approval remain outstanding.

## Integration

Place this folder at `assets/branding/` in the repository.

README image: `![FrameGuard Live](assets/branding/frameguard-live-horizontal-white.png)`

PyInstaller: add `--icon "$ROOT/assets/branding/frameguard-live.icns"` to the existing build command in `scripts/build-macos-app.sh` (before the Python entry point). Rebuild and verify the app icon in Finder and Dock on macOS.

The macOS build now uses the .icns automatically. Local and remote browser headers use the white-backed horizontal logo for consistent contrast; 32px PNG is used as browser favicon and 256px PNG as Apple touch icon. Only these three files are served by explicit static routes and included in the dashboard runtime package.
