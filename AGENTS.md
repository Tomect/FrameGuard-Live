# FrameGuard Live — development instructions
FrameGuard Live is AI-generated software developed using OpenAI ChatGPT under TEC Team direction. Preserve this disclosure in every README.
- Read docs/requirements/SRS.md, docs/requirements/REQUIREMENTS-TRACEABILITY.md and docs/design/DESIGN-DECISIONS.md before changing behaviour.
- The historical NDW-SRS-001 v1.0 baseline is not superseded by the recovered summary. Do not invent original requirement IDs, quotations or approvals. Record new decisions and amendments explicitly.
- Preserve disarmed startup, independent health and arm states, confirmation gates, fallback timing and global latch semantics. Never silently bypass confirmation.
- Keep diagnostics asynchronous and separate from authorised fallback.
- Do not commit credentials, private show data, proprietary SDK binaries, compiled helpers or caches. Review diagnostic exports for disclosure.
- Use feature branches and pull requests. Run Python compileall, unittest discovery, web and shell checks before committing functional changes; record actual results and blockers. Do not claim simulated tests prove physical operation.
- Update traceability, changelog, known limitations and tests with changes. Keep the version unchanged for documentation-only edits.
- Public distribution requires licence review, native packaging and physical acceptance. Do not imply production approval.
