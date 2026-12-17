# V13 Phase 1 integration audit (draft; NOT production ready)

Audited immutable PR-06 stack heads: private 751afd1deb17482474e6879d9218803f82cba661, public df562d556f0959b5923018736e3f2c0e8a33330a. Both production main and earlier PR branches unchanged.

## Results
111 original tests executed together locally on Python 3.13.5; all passed. 17 tested source/test blobs matched the PR-06 Git tree. After targeted fixes, 117 tests passed (6 additional boundary cases). Tests use local Git remotes, synthetic media, mocked GitHub calls and selected matrix function excerpts; not a complete private engine execution. No generation provider or production Actions workflow invoked. Existing worker shell-helper portions tested from local fixtures. Full Actions schema lint and actual Ubuntu/Python 3.11 integration still pending.

## Fixes
- A uniquely incomplete release upload with a private fallback ref no longer prevents recovery. Skip that incomplete release asset, read only matching regular Git blob parts (no archive tree extraction or symlink following), assemble locally, retain downstream checkpoint identity/hash verification. Duplicate/ambiguous assets and unavailable fallback fail closed.
- Timeline accounting matches existing rendering threshold for room callouts <=0.5s. V13 Code Doctor failure now stops prep before API use. Optional shard Shorts candidate failures no longer block long-form rendering. Missing officer status fails closed in V13 merge. Creative algorithms unchanged.
- Upstream release metadata confirms exact asset ffmpeg-N-130073-g2a475454f8-linux64-gpl.tar.xz, 64,991,388 bytes, SHA-256 9a931d80b6a1faf87e6f1d639f8828a2809786d89d23c7e7f381d81cd1dbefa1. Source: https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/tag/autobuild-2026-12-16-12-43 . Pin digest in workflow and installer; installer verifies downloaded bytes before extraction. Sandbox DNS/network blocked binary download; metadata digest confirmed, archive bytes NOT independently verified. No repository variable or settings changed.

## Remaining NO-GO gates
- Exact candidate Python 3.11 Linux wheel set cannot be installed or resolved in this offline sandbox; pip had no available index results. Current local runtime is Python 3.13.5. Full pip install/check/imports and FFmpeg archive download/hash verification on isolated compatible runner mandatory before rollout; wheel hashes/interpreter patch/action commit pins still incomplete.
- Live checkpoint upload, cancellation, release delivery and state sync not tested. Partial checkpoint persistence still fails closed on incomplete single-record uploads; manual repair may be necessary. No guaranteed zero-API partial resume.
- GitHub concurrency isn't a durable FIFO queue or cross-repository lock. Legacy workflows must not overlap. Public worker logs and dispatch metadata are not guaranteed private; do not supply credentials or sensitive inputs. Full credential scope and branch protection review pending.
- Existing creative media, narration, BGM, archival correctness, long video rendering duration/quality, optional Shorts output and Termux device behavior require real approved smoke/regression tests. No auto-merge, paid API generation, production render or deployment.

Verdict: NO-GO for production, ready for additional offline/environment validation only. Review integration fixes and dependency/security gates before any production rollout.
