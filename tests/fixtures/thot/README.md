# THOT manifest fixtures

Published manifests, fetched unmodified (MIT, cryptoAGI) to test `thot/` against cryptoAGI/sagi
`engine/THOT_MANIFEST.md`. `SHA256SUMS` pins the bytes.

| file | from | why |
|---|---|---|
| `savante@1fcca89.json` | cryptoAGI/savante `savante.thot.json` @ 1fcca89 | §5 root vector; refused by §3a 1(b) (doctrine_root, no algorithms.doctrine_root), as the spec says |
| `jaimla@8b57ccf.json` | cryptoAGI/jaimla `jaimla.thot.json` @ 8b57ccf | §5 vector, one custom facet, `git_blob` (condition G) |
| `luvai@0c1eef7.json` | cryptoAGI/luvai `luvai.thot.json` @ 0c1eef7 | §5 vector, compound `verse.xml` |
| `savante-gen7@e95a135.json` | cryptoAGI/savante @ e95a135 | P for the generation-8 manifest mirrored in `savante/page/canon/` (§7 V6) |
| `savante-gen10@56fa4bd.json` | cryptoAGI/savante @ 56fa4bd | the canon's current generation (2026-12-11) |
