# Git and release preparation

FrameGuard Live is maintained in the [Tomect/FrameGuard-Live repository](https://github.com/Tomect/FrameGuard-Live). Use a branch and pull request for changes. Keep the application source, documentation, tests and original alert tone tracked; build the native NDI helper on the target Mac using the official SDK. Do not commit compiled helpers, caches, proprietary SDK runtime, credentials, personal show data or local package archives.

The maintenance change removes generated files from the current tracked tree, not from historical commits. Review history, rights and any private data before any release. No history rewrite is authorised. See [distribution gates](DISTRIBUTION.md). An approved application licence should be committed as LICENSE before public distribution.

To update a clean local checkout:
```sh
git switch main
git pull --ff-only origin main
```

If local generated files have tracked modifications, stop the application, inspect git status and back up or stash those specific files before pulling. Do not discard unrelated source changes. The launcher rebuilds the helper on the next start if the SDK is installed.

Tag only a verified version commit, e.g. `git tag -a v0.12.0 -m "FrameGuard Live development pre-release"`, then `git push origin v0.12.0`. Use separately built, tested and appropriately licensed release artefacts and checksums. Mark development builds as pre-releases. No public distribution approval is implied.

[CI workflow](https://github.com/Tomect/FrameGuard-Live/actions/workflows/test.yml) checks pull requests and main. Before merging a functional PR, review all four matrix jobs. CI does not build or redistribute the proprietary runtime. Enforce required checks via repository settings if available on the repository plan. CI runner usage may incur costs.
