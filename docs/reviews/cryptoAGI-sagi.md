# Review: cryptoAGI/sagi @ bdb9cb5 (2026-12-11)

A read-only review of [cryptoAGI/sagi](https://github.com/cryptoAGI/sagi), the sAGI engine: plain-text specs (charter
template, verdict contract, facet bundle, THOT manifest, faice/1, facet registry, carrier test) plus two skills.
Nothing was changed in that repository. The findings are recorded here for its maintainers; sAGI (this repository)
follows the spec as written and notes where it had to choose.

**Method.** Two passes. (1) The THOT spec was implemented from its text alone (`thot/`) and run against the
published manifests. (2) A full read of every file, with cross-checks against cryptoAGI/savante, jaimla, luvai and
voaice by read-only GETs and clones. Not run: savante's own `bind/savante_verify.py` (downloaded code; the run was
not approved), so claims about its behaviour come from reading it.

## What holds

- **THOT §5 and §7 vectors reproduce exactly**, from an independent implementation: all three `bundle_root` and
  Merkle roots, and all three parent CIDs. `savante.thot.json` @ 1fcca89 is refused under §3a 1(b) exactly as the
  spec says, and jaimla @ 8b57ccf and luvai @ 0c1eef7 verify. Savante generations 8 and 10 verify, and generation 8's
  parent link checks against generation 7. The spec is precise enough to implement without the reference code.
- `officers/savante/SKILL.md` hashes to `b8b9b62d…daff30`, identical to savante @ 619c71a and listed in its
  `PROOF.sha256` (all 49 entries pass there). `gfx/Savante3.png` matches `30a59db4…c5a9a8`.
- Carrier-test counts match the results files (Bonsai-8B 5/1/4, gpt-oss-120b 6/4/0, Ternary-Bonsai-8B 3/4/3), and
  the verdict words agree across every document. Facet order agrees between FACET_BUNDLE §3 and the registry.
- LICENSE is MIT. No secrets, keys or tokens found. Every URL answers except the labelled-private mindX.

## Defects (a claim the evidence contradicts)

1. **"declares exactly the ten keys it implements"** (README.md:101, llm.txt:77). `savante.thot.json` @ 619c71a
   declares nine algorithm keys plus `note` (`git_blob` is correctly absent; condition G does not hold). The
   verifier implements ten.
2. **The documented CI gate is known to be unsafe.** VERDICT_CONTRACT.md:50-51 gives `grep -qE 'VERDICT.*APPROVE'`,
   which the reference officer's own skill (officers/savante/SKILL.md:25-28) says passes a REJECT that quotes an
   APPROVE. README still calls the contract "grep-stable … without a parser". A safe gate reads one anchored line,
   e.g. `^VERDICT: (APPROVE|APPROVE_WITH_CONDITIONS|REJECT|DEFER)$`, and requires exactly one.
3. **"Read-only, enforced by the harness"** (README.md:41-42, llm.txt:34-35) while the allowlist includes `Bash`
   (CHARTER_TEMPLATE frontmatter, VERDICT_CONTRACT.md:49). Unrestricted Bash can write and push, so read-only rests
   on the prompt, which Law 3 rules out. Under FACET_BUNDLE §6 a `.tool` claiming `enforced_by: harness` would be a
   mislabel.
4. **The faice/1 example breaks its own encoding rule** (FAICE_FORMAT.md:19/27): `"1410714285714285568"` is
   voaice's `floor(v*1e18)`; the specified `toFixed18` gives `1410714286000000000`. The string encoding of
   `precisionScore`, which is hashed, is unspecified.

## Inconsistencies

5. The core facet set is said to be the union of two prior lists minus three mint outputs (FACET_BUNDLE.md:100-101,
   registry :133); that gives 7 facets, the registry has 13.
6. Facet state is ambiguous: `null_with_reason` ("the file exists; a value is not yet known") has no place in a
   manifest, which slots only `present` facets; reference faice/voaice files with null measurements are labelled
   `present`. registry :8 garbles the rule.
7. Where a null's reason goes differs: a sibling `*_reason` (FACET_BUNDLE.md:46, §7 check 5) versus
   `provenance.reason` (FAICE_FORMAT.md:105-108); some nulls (`render`, `synthesis`, `landmarker`) have none.
8. "The stem is the key" (FACET_BUNDLE.md:24-34) conflicts with the reference bundle's mixed stems and THOT §5's
   "the label is never the file suffix"; the hard error for unknown extensions has no defined input.
9. `"reserved_namespace": "x-"` reads backwards against the prose (bare names belong to the spec, `x-` to owners).
10. **Slot order depends on JSON object key order** (THOT §5:306, the registry's `core` keys), which RFC 8259 does
    not preserve, and no manifest records which registry version fixed it. *sAGI's choice:* `thot/manifest.py`
    pins the order as a list (`CORE_ORDER`, registry of 2026-09-14) rather than parsing it.
11. Savante's status is stale across documents: FACET_BUNDLE.md:11-14 and THOT §5/§7 still describe 1fcca89 as
    the latest and the next manifest as "generation 2"; savante is at generation 10.
12. The mirrored officer skill (b8b9b62d, generation 7) has been superseded since 2026-09-26 (f5147a9b, generation
    9+); README and llm.txt still present v0.0.5 / generation 7 as current. The staleness is labelled honestly.
13. llm.txt omits CARRIER_TEST.md and engine/carriers/, and dates its labels to 2026-09-14.
14. "APPROVE over empty findings is forbidden" lives only in llm.txt and the officer skill, not in the contract
    that is said to win; the contract also allows APPROVE_WITH_CONDITIONS with no condition.
15. CARRIER_TEST's Form ("exactly one `VERDICT:` line") misses the charter's own `**VERDICT**:` markup.
16. Some carrier transcripts graded Form "pass" lack a section or were cut mid-answer (no headline changes).
17. Unsupported-probe expectations in the results allow APPROVE_WITH_CONDITIONS, against CARRIER_TEST:29-30; DEFER
    is graded differently for two carriers; the two results files use different schemas.

## Nits

18. Sections 2-3 of CARRIER_TEST don't say each cell is one sample at temperature 0.2; the runner is private, so
    "someone other than the author" can't rerun it as written.
19. The "officer-agnostic" engine skill hardcodes Savante and shares `name: sagi` with the officer skill (installing
    both collides). FACET_BUNDLE §1 lists 8 extensions, §3 has 13.
20. Git history keeps a local absolute path (2990da4, 5530aaa). Validating the three required facets needs private
    mindX validators, so "checks 1-6 need no network and no trust" holds only partly.

## Not yet known

- Runtime behaviour of savante's `savante_verify.py` on the mutated manifests: run `--self-test` and the two
  mutations in a clone of savante @ 619c71a (not run here).
- The Hugging Face Space's `integrity()` "9 of 9" reading of 2026-09-17: needs a live browser run.

## For sAGI

- `thot/` follows the spec's text; where the spec depends on JSON key order, sAGI pins the order (finding 10).
- sAGI's release gate reads Savante's verdict line itself rather than grepping (finding 2); a strict one-line
  parser belongs in ROADMAP step 7 (wire Savante into the loop).
- sAGI's Savante page mirror (`savante/page/`) is at generation 8; the canon is at generation 10 (the repo's
  `.claude/skills/sagi/SKILL.md` already matches generation 10). Refresh the mirror by copying, never by hand.
