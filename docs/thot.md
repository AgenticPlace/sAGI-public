# THOT manifests in sAGI

A THOT manifest turns a bundle of facet files (persona, agent, model, prompt, tool, skill, voice, face…) into one
content-addressed thing anyone can check offline. sAGI implements the format `sagi.thot_manifest/1` as specified in
[cryptoAGI/sagi `engine/THOT_MANIFEST.md`](https://github.com/cryptoAGI/sagi/blob/main/engine/THOT_MANIFEST.md),
in `thot/`, with no dependencies (keccak256 included).

**A THOT needs no token.** Its name is its CID, and verifying it needs no network, no chain and no iNFT. Binding a
manifest to an iNFT (mindX's ERC-7857 path) stays optional, and minting stays a DEFER for the operator.

## Commands

```bash
python -m thot verify FILE [--root DIR] [--path FACET=FILE] [--parent P.json] [--json]
python -m thot identify FILE                 # the manifest identity and the file identity (§2: they differ)
python -m thot bind CONFIG.json [--out F]    # write a manifest from a bundle config
python -m thot store FILE --to arweave|lighthouse|pinata   # upload a verified manifest, ledger the receipt
```

`verify` exits 0 when verified, 1 with findings, 2 when refused (including a malformed manifest). It prints what it
checked, what it could not check (and why), and every finding. The `VERIFIED` line names its scope: structure and
identity always; facet bytes only with `--root`; the parent only with `--parent`. `store` checks structure and
identity, not facet bytes.

| spec | what `thot/manifest.py` does |
|---|---|
| §2 | canonical form; `thot:<sha256>`, CIDv1 raw (`bafkrei…`), `thot-<cid>`, keccak256 `contentRoot`; the file identity kept apart |
| §3 | structural fields S1–S11 compared by exact JSON value and type; `at_locator` must equal `locator_holds` membership; unexpected keys in `bundle_root`/`merkle` are findings |
| §3a | refuses before any digest: duplicate keys, wrong schema, non-string note, missing/unknown/other-valued algorithm keys, condition G (a `git_blob*` key inside `facets[]`/`custom[]`) |
| §5 | `bundle_root` and the real 64-leaf keccak Merkle tree, padding `keccak256(b"")`, unsorted pairs, persona as ternary head |
| §6 | the rung derived from evidence (`referenced → committed → stored → attested`), never asserted |
| §7 | V1–V5 offline; V6 when you supply P's file (`--parent`): identity-only scope, the parent's other algorithm keys listed as not verified, its generation compared as an exact integer; never follows the network (V7) |
| §8 | steps 0–4, 6 and 7. Step 5 (derived facets reproduce from their generators) is reported as not verified |

## Checked against the published manifests

The three test vectors in the spec's §5 table (bundle_root and Merkle root) and the three parent CIDs in §7 all
reproduce. As the spec says, `savante.thot.json` @ 1fcca89 is refused (a doctrine root without
`algorithms.doctrine_root`), while jaimla @ 8b57ccf and luvai @ 0c1eef7 verify. The generation-8 Savante manifest
mirrored in `savante/page/canon/` verifies byte for byte against the mirrored facet files, and its parent link
verifies against the published generation 7. Fixtures: `tests/fixtures/thot/`.

## Bind config

```json
{
  "root": ".",
  "bundle": {"id": "my-officer", "officer": "Name", "generation": 1, "parent": null,
             "parent_reason": "genesis: no earlier manifest of this bundle"},
  "facets": {"persona": "my.persona", "agent": "my.agent", "prompt": "my.prompt"},
  "absent": [{"facet": "model", "state": "absent", "reason": "not authored"}],
  "locator": "github.com/<owner>/<repo>@<40-hex commit>",
  "locator_holds": ["persona", "agent", "prompt"],
  "license": "MIT"
}
```

`bind` refuses without a `persona` facet (the registry requires it; it is the Merkle ternary head), with an
unnamespaced custom facet, or with a malformed locator. List a facet in `locator_holds` only if its bytes at that
commit are the bytes you bound (§6). A later generation sets `generation` to P's + 1 and `parent` to P's
`identity.cid`, taken from the published P file (§7 G2).

## Storing a manifest

`store` uploads the manifest's file bytes through `thirdparty/storage` (see [storage.md](storage.md)) and appends
the receipt, with both identities, to `data/thot_ledger.jsonl`. It does not rewrite the manifest: a manifest's
rung is part of its identity, so recording `stored` means binding again with the `dataTx` as evidence. Arweave is
the natural home: a manifest is a few kilobytes (inside Turbo's free tier), carries only digests, and is meant to
be permanent.

## sAGI's own bundle

sAGI (this repository) has an agent facet (`.claude/agents/sAGI.agent`), a prompt (`sAGI.prompt`) and a skill,
but no persona of its own, so `bind` refuses a sAGI bundle today. Whether sAGI's persona is Savante's
(`savante === sAGI.agent`, per the canon) or a new one is the operator's decision (ROADMAP step 6).
