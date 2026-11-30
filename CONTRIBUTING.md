# Development

Use Python 3.10+ and Apple Silicon macOS for hardware testing. Run `python3 -m unittest discover -s tests -v` and `python3 scripts/check_web.py` (Node.js). A C++ compiler enables the synthetic integrity test. Native NDI SDK hardware checks are separate and require the official SDK. Tests must not target a live QLab workspace. Use test data (`--data-dir ./test-data`) and simulated OSC endpoints. See docs/DISTRIBUTION.md before sharing code or binaries. Licensing and contribution terms remain pending owner review.

## Repository hygiene
Build the native receiver locally with the launcher or `./ndi_probe/build.sh`. Generated Python caches, the compiled receiver, SDK libraries, local packages, test artefacts and private show data are ignored. Keep source, synthetic fixtures and the bundled original alert tone tracked. Do not use forced adds to bypass ignore rules. Check `git status --short` and `git diff --cached --stat` before every commit. Existing history is retained; removing a file from the current tree does not erase historical copies.
