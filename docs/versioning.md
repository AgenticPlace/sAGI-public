# Versioning

## The repo release: `VERSION`

sAGI's release number is in [`VERSION`](../VERSION) and is exposed as `kernel.__version__`. Each release
adds **0.0.1**, and each digit **rolls over at 10**:

```
0.0.3 → 0.0.4 → … → 0.0.9 → 0.1.0 → … → 0.9.9 → 1.0.0 → … → 1.9.9 → 2.0.0
```

Minor and patch always run 0–9. Major is unbounded.

**One exception: v1.0.0.** On 2026-12-11 the operator called v1.0.0 as a milestone directly after v0.1.0,
instead of the counter reaching it. The ROADMAP's 1.0.0 criteria were not all met at that point, so they carry
over unchanged as the road to v2.0.0, and CHANGELOG v1.0.0 lists what was open. The rule resumes from 1.0.0:
the next release is 1.0.1, and only the operator can call another jump.

### Releasing

```bash
python scripts/bump_version.py --dry-run     # print the next version; change nothing
python scripts/bump_version.py               # write it to VERSION
# update CHANGELOG.md, then:
git commit -am "release: vX.Y.Z"
python scripts/bump_version.py --tag         # annotated tag vX.Y.Z on that commit
git push origin master vX.Y.Z
gh release create vX.Y.Z --notes "<CHANGELOG section>"
```

`--tag` never bumps. It refuses unless `VERSION` is committed and unchanged and the tag doesn't exist yet, so
`git show vX.Y.Z:VERSION` always reads `X.Y.Z`.

## Three numbers that are not this one

The sAGI skill warns that version strings are easy to conflate. **The repo release is only the number in
`VERSION`.** These are separate:

| number | where | what it versions |
|---|---|---|
| **v0.0.5** | `.claude/skills/sagi/SKILL.md`, "sAGI v0.0.5" | the **Savante office**. Each step is *earned* by a checkable artefact (a verdict record, a CI-gate run, a ledger entry), not by a release |
| **improve.skill** (0.0.38 per `.history`) | same file, "improve.skill" section; the count lives in `.claude/skills/sagi/.history` | the skill's **improvement loop**: interaction *n* maps to `n//1000 . (n%1000)//100 . n%100` (1000 verified interactions = 1.0.0) |
| **0.1.0** | `savante/page/canon/sAGI.agent` | the facet renderer's default, not a release number |

## Provenance of the bundled skill

| file | source | sha256 |
|---|---|---|
| `.claude/skills/sagi/SKILL.md` | [cryptoAGI/savante](https://github.com/cryptoAGI/savante) `.claude/skills/sagi/SKILL.md` at `b64f314` (last changed in `70009b5`, generation 9: improve.skill) | `f5147a9bcc978251964121f1e55b0f635ebb5883a97c2108a435f4b4b1612169` |
| `.claude/agents/savante.md` | cryptoAGI/savante `.claude/agents/savante.md` at `b64f314` | `2cf2d3b6a42c9438f89c6dc3bae833486e356795a997e8a0f932205d2fe18c3a` |
| `.claude/skills/sagi/.memory` | cryptoAGI/savante, same path, at `b64f314`: append-only JSONL of the skill's interactions | `a22b791941d1db3da9dffc5c688d214b2bbbe298dc2fdeef16b3b6a9c9592d77` |
| `.claude/skills/sagi/.history` | same, at `b64f314`: derived from `.memory` by `bind/skill_history.py`; 38 verified, so improve.skill is **0.0.38** | `28f4f27fb12233be47571e71a7d98fcae57820a7b1d1e4ffbeade28c09816542` |
| `.claude/agents/sAGI.agent` | cryptoAGI/savante `sAGI.agent` at `b64f314`: the agent-class facet (`savante === sAGI.agent`), identical to `savante/page/canon/sAGI.agent` | `e5a8b0111b3b3d342d5f01057c019044bca46a592ee18ca1ec1e031c4263a650` |

All of these files are copied byte-for-byte and never edited here; the canon wins. To update them:

```bash
git -C ../savante pull && cp ../savante/.claude/skills/sagi/SKILL.md .claude/skills/sagi/ \
  && cp ../savante/.claude/skills/sagi/.memory ../savante/.claude/skills/sagi/.history .claude/skills/sagi/ \
  && cp ../savante/.claude/agents/savante.md .claude/agents/ && cp ../savante/sAGI.agent .claude/agents/
```

Then record the new commit and sha256s in this table.

`savante/page/` is a separate, older local-first build of the Savante page (canon files as of `5544fa7`). Its own
`skills/sagi/SKILL.md` is the earlier v0.0.5 text without improve.skill. It stays as it is, because the page's
integrity check pins those bytes.
