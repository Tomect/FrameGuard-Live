# Git and release preparation

The source archive is suitable for an initial **private** Git repository. It contains no SDK runtime, personal show data, event database, compiled helpers or credentials. `.github/workflows/test.yml` runs the SDK-independent suite on Linux and macOS with Python 3.10 and 3.13; CI has not been executed on GitHub yet.

After extraction, open Terminal in the source folder:

```sh
git init -b main
git add .
git status --short
git diff --cached --stat
git commit -m "Initial FrameGuard Live v0.10.0 development baseline"
```

Create a private, empty GitHub repository named `frameguard-live`, then use its actual remote URL:

```sh
git remote add origin YOUR_PRIVATE_REPOSITORY_URL
git push -u origin main
```

Do not make the repository public before approving the application licence, reviewing third-party rights, and confirming you have authority to publish the source. Review `docs/DISTRIBUTION.md`. No open-source licence is assumed. An approved licence should be committed as `LICENSE`.

When the release gates are met, tag the verified commit (`git tag -a v0.10.0 -m "FrameGuard Live development pre-release"`) and push the tag. Use GitHub Releases to attach separately built, tested and appropriately licensed macOS artifacts and SHA-256 checksums. Mark development builds as pre-releases. Do not commit SDK binaries or local runtime ZIPs to Git history.
