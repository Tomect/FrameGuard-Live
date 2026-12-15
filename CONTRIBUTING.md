# Development

Use Python 3.10+ and Apple Silicon macOS for hardware testing. Run `python3 -m unittest discover -s tests -v` and `python3 scripts/check_web.py` (Node.js). A C++ compiler enables the synthetic integrity test. Native NDI SDK hardware checks are separate and require the official SDK. Tests must not target a live QLab workspace. Use test data (`--data-dir ./test-data`) and simulated OSC endpoints. See docs/DISTRIBUTION.md before sharing code or binaries. Licensing and contribution terms remain pending owner review.

## Repository hygiene
Build the native receiver locally with the launcher or `./ndi_probe/build.sh`. Generated Python caches, the compiled receiver, SDK libraries, local packages, test artefacts and private show data are ignored. Keep source, synthetic fixtures and the bundled original alert tone tracked. Do not use forced adds to bypass ignore rules. Check `git status --short` and `git diff --cached --stat` before every commit. Existing history is retained; removing a file from the current tree does not erase historical copies.

## Continuous integration
[FrameGuard CI](https://github.com/Tomect/FrameGuard-Live/actions/workflows/test.yml) runs on pull requests to main, pushes to main and manual dispatch. The four-job matrix covers Ubuntu 24.04/macOS 15 and Python 3.10/3.13 with Node.js 22. CI requires zero skipped tests, checks repository hygiene and Python/JS/shell syntax, runs the C++ integrity algorithm through the regression suite and runs Chromium smoke on Ubuntu/Python 3.13. No SDK, live QLab, secrets or deployment privileges are used. Action revisions are pinned by commit SHA; browser test dependency is explicitly versioned. Update and review these pins periodically.

Local equivalent (Python 3.10+, Node.js, C++ compiler):
```sh
python3 -m compileall -q watchdog tests scripts
python3 scripts/run_tests.py
python3 scripts/check_web.py
bash -n 'Launch FrameGuard Live.command'
bash -n 'Launch Remote Dashboard.command'
bash -n ndi_probe/build.sh
bash -n scripts/package-macos-runtime.sh
```
For browser smoke, use a virtual environment and install playwright==1.56.0 and its Chromium browser, then `PYTHONPATH=. python tests/browser_smoke.py`. Run `python3 scripts/rehearse.py` for a synthetic eight-camera individual and global recovery scenario. CI is not physical acceptance. Require successful matrix checks before merging future functional PRs; branch protection requires separate repository administration. Hosted runner minutes may count against the private repository's allowance.

GitHub Actions checkout/setup-python/setup-node use SHA-pinned v6 revisions with Node.js 24 action runtimes; project JavaScript checks still use Node.js 22. These are separate runtimes.
