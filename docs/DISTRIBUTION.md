# Distribution gates — FrameGuard Live

The repository is a source-development candidate. Application licensing is pending owner approval; no open-source licence has been selected. Do not represent it as open source or grant redistribution rights until the owner adopts a licence. No proprietary SDK headers, libraries, installers or licence text are committed.

Official guidance (review against the actual installed SDK agreement):
- https://docs.ndi.video/all/developing-with-ndi/sdk/licensing
- https://docs.ndi.video/all/developing-with-ndi/sdk/software-distribution
- https://docs.ndi.video/all/developing-with-ndi/sdk/3rd-party-rights
- https://ndi.video/

The SDK distribution terms require an application EULA covering the applicable SDK requirements, third-party notices including Processing.NDI.Lib.Licenses.txt, links near NDI controls and in docs/site, and application-private runtime placement. Codec obligations may also apply. Renaming to FrameGuard Live is not trademark clearance. Obtain owner/legal review of the exact agreement, application EULA, codec obligations, and project licence before publishing. Include all required notices in the final binary distribution. The SDK runtime remains separately licensed.

## Local Apple Silicon runtime test

Install the official SDK and Xcode CLI tools on the build Mac. Identify the actual SDK agreement path (not guessed). Set `NDI_EULA_PATH` to it. If automatic discovery fails set `NDI_SDK_DIR`, `NDI_LIB_PATH`, and `NDI_NOTICE_PATH`. Run `./scripts/package-macos-runtime.sh` from the source checkout. It builds the helper, stages `libndi.dylib` and notices, rewrites the helper load path to its private runtime, checks for unresolved non-system dependencies and ad-hoc signs the helper. It creates a local ZIP; Python 3.10+ is still required. No SDK is required on a target Mac if all runtime dependencies are covered. It is not a self-contained .app and does not bundle Python. Do not distribute it before legal review. If dependency checks fail, investigate the SDK version rather than bypassing them.

## Release checklist

- [ ] Verify source rights and select an application licence; add approved LICENSE and EULA.
- [ ] Review exact SDK licence, third-party notices, codec requirements, and product-name/branding obligations.
- [ ] Build the package on Apple Silicon; inspect `otool -L` and `lipo` output.
- [ ] Test on a clean Mac without development SDK or global NDI runtime, including HX discovery and frame reception.
- [ ] Build a self-contained Python/macOS app bundle if required, sign with Developer ID, notarise and staple.
- [ ] Verify local and remote Safari/iOS, network diagnostics, real OSC/QLab fallback and eight simultaneous cameras; run 12-hour soak test.
- [ ] Run GitHub CI; review public source and remove private configuration, logs and credentials.
- [ ] Publish reviewed version, release notes, checksums and properly licensed release artifacts. Mark pre-release until production acceptance.

No public repository or release has been created by this package.

## Self-contained macOS application candidate
See [macOS build instructions](../macos/README.md). The full local bundle includes a frozen Python interpreter and application-private NDI runtime. The SDK-independent CI build contains no NDI runtime and cannot establish native compatibility. The package is ad-hoc signed only; clean-target, Python/third-party notices, SDK/application EULA, Developer ID signing and notarisation remain release gates. No public release authorisation.
