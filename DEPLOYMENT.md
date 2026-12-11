# The when-ready deployment standard

sAGI ships **when it is ready, not when a date arrives.** A release is ready when every gate below passes, with
evidence. There are no time estimates anywhere in this process. If a gate fails, the release waits, however
long that takes.

The standard follows Savante's discipline: a claim is *known* when it survives verification, and *not yet known*
otherwise. "It should work" is not evidence.

## The gates

A release candidate is the commit that would be tagged `vX.Y.Z`. Each gate names the evidence it needs.

### Gate 1: version and changelog
- `VERSION` is the previous release + 0.0.1, under the rollover rule (`python scripts/bump_version.py --dry-run`
  printed it before the bump).
- `CHANGELOG.md` has a `## vX.Y.Z` section that describes this commit.
- README, `docs/architecture.md` and `docs/index.md` give the same version.

### Gate 2: clean tree and clean contents
- `git status --porcelain` is empty.
- No secrets: `git grep -nE '\b(hf_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,}|gsk_[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,})'`
  finds nothing, and `.env` is not tracked.
- No models, binaries or logs beyond the documented benchmark record (`git ls-files | grep -E '\.gguf|tar\.gz'`
  is empty).
- If the release makes sAGI public, regenerate the repository map without private names first:
  `python tools/repo_map.py --public-only`. The private names are in git history from v0.0.6 on, so going
  public needs a rewritten history or a fresh public repository, not only the regenerated file. The same holds for
  `tools/repos.txt` (private names), `skills/` (operator notes) and `docs/reviews/cryptoAGI-org.md` (names
  private repositories): leave them out of, or scrub them from, any public repository.
- Since v1.0.1 the public repository is AgenticPlace/sAGI-public. Its tree is built with
  `tools/public_export.sh vX.Y.Z OUTDIR`, which does the above and ends with `tools/public_scan.py`: any
  private repository name in the built tree (beyond the accepted provenance names) fails the export.
  Commit the built tree with `git add -A --force`: vendored sources carry their own `.gitignore` files, and a
  plain `git add -A` silently left 62 tracked files out of the first public commit. Check that
  `git ls-files` equals the release's `git ls-tree -r --name-only` minus the scrubbed paths, then push, tag
  `vX.Y.Z` and `state0`, and release.

### Gate 3: fresh install
- In a new scratch directory: clone, run `./install.sh`, and see `sAGI X.Y.Z installed`.
- `.venv/bin/pip check` reports no broken requirements.
- `run.py` serves `<title>sAGI</title>` on `:8081` and logs `gitmind active`. Then stop it.

### Gate 4: tests
- `pip install -r requirements-dev.txt && python -m pytest -q tests` passes, including
  `tests/test_recovery.py`, which proves ⤺ state0 keeps the release on a throwaway clone.

### Gate 5: links and licence
- Every link in README and docs returns 200. Check with a browser user agent; some sites block bare curl.
- `LICENSE` is present. `pyproject.toml` builds metadata with the newest setuptools and no warnings
  (`python -m build`).

### Gate 6: Savante
- A read-only Savante review of the candidate (the bundled sAGI skill, or the `savante` agent charter) returns
  **APPROVE**, or **APPROVE_WITH_CONDITIONS** with every condition met before tagging.
- Read the verdict from its `VERDICT:` line, not from a grep exit code.
- The verdict and how its conditions were met go into the GitHub release notes.
- **REJECT** or **DEFER** stops the release. DEFER means the decision needs the operator's signature.

### Gate 7: tag and publish
- `python scripts/bump_version.py --tag`. It refuses unless `VERSION` is committed and the tag is new.
- `git push origin master vX.Y.Z` pushes the commit and the tag together.
- `gh release create vX.Y.Z` with the CHANGELOG section, the Savante verdict, and the attribution line.
- Confirm with `git ls-remote --tags origin` and `gh release view vX.Y.Z`.

## Running a deployment

Releases publish to GitHub (`AgenticPlace/sAGI`). A machine *running* sAGI is deployed only from a tag:

```bash
git fetch --tags && git checkout vX.Y.Z
./install.sh
.venv/bin/python run.py
```

- Bind to loopback, or put it behind an authenticating proxy. The admin drawer can hard-reset the repo and
  approve code changes, so **never expose `:8081` publicly.**
- From v0.0.6 on, state0 follows the release automatically, and restores run on `sagi/restore-*` branches.
- For a public demo, run with self-coding off.

## When a deployment goes wrong

1. Turn **self-coding** off in the admin drawer.
2. Use `git reset --hard vX.Y.Z` to return to the release. Runtime memory in `data/` and `.gitmind/` survives.
3. Note what happened in `data/journal.jsonl` and open an issue. The next release passes all the gates again.

## Small changes

Documentation-only commits may go to `master` between releases without a tag. They still pass Gates 2 and 5.
Anything that changes code, dependencies, the licence or `VERSION` goes through every gate.
