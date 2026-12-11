# Personas: the engine and who it speaks as

**sAGI is the engine.** The kernel, the body, the invariant, the selfcoder, gitmind, storage and THOT all belong
to the engine. A **`.persona`** is an identity the engine can carry. Savante is one persona; it is also the gate
every release passes. The set and its sources are in [personas/README.md](../personas/README.md).

## How a persona is carried

| step | what |
|---|---|
| choose | `SAGI_PERSONA=<name>` in `.env` or the shell, or the persona menu in the header (`sAGI` = none) |
| prompt | `Mind.system` = `sAGI.prompt` + `body/prompts/system.md` + the persona section (`personas.prompt_for`) |
| section | the persona's own `system_prompt`, or one built from its boardroom fields (name, role, description, style, expertise) |
| speaker | answers end the prompt with `<persona>:` instead of `sAGI:` |
| what does not change | the selfcoder uses the engine prompt only (`Mind.engine_system`); the invariant, sandbox, governor and recovery are the same for every persona |

**Engine requirements.** A persona may need more than a prompt. If its registry entry names an `engine`
module, the engine runs that module:
- `before(text, session, model)` runs before the model:
  - it adds to the system prompt, or replaces it (`replace_system`, e.g. a compact prompt for a small model);
  - it can return a banner, which is shown first;
- `after(answer, pre, session)` runs after the model: whatever it returns is appended;
- `session` is the persona's own state for this conversation. It is held in memory and cleared on every persona
  switch;
- `SELF_EDIT = False` keeps the person's words out of the selfcoder.

drAIML uses them all:
- before the model: triage first, then the compact prompt on small models, and the Socratic premises;
- after the model: the Socratic questions, the Hippocratic review and the disclaimer;
- throughout: no self-edits while it consults. The selfcoder still
gets the engine prompt only.

An unknown name is ignored, and the engine speaks as sAGI. A persona section always opens by saying that the
engine's rules still hold.

## THOT compatibility

Every persona has a `sagi.thot_manifest/1` (the format of cryptoAGI/sagi `engine/THOT_MANIFEST.md`; see
[thot.md](thot.md)):

- **Published bundles** (savante, jaimla, luvai) carry their own manifest. sAGI copies the bundle byte for byte
  and verifies it with `--root`, so the facet bytes are checked too.
- **Every other persona** gets a generation-1 manifest bound by `tools/bind_personas.py`. It uses bundle id
  `sagi.<name>` (which cannot collide with a bundle's own id) and the locator
  `github.com/AgenticPlace/sAGI@<commit>`. The persona facet is present; the other twelve core facets are absent,
  each with a reason. `locator_holds` lists the persona only when its bytes at that commit match, so the rung is
  `referenced` and nothing more is claimed.
- A changed persona is a **new generation** (THOT §7). The binder refuses to overwrite generation 1 with
  different bytes.

## With or without an iNFT

**Without** is the default and is complete. The manifest's CID is the persona's name, and anyone can verify it
offline with `python -m thot verify`. No chain, wallet or token is involved.

**With**: `python -m thot inft-plan <manifest> --root <dir>` verifies the manifest, then prints an **unsigned plan**:

- `THOTCommitmentRegistry.issueTHOT4096(root, ternaryHead, ternaryHeadIndex, cid, metadataURI)`. `root` is the
  64-leaf Merkle root; `ternaryHead` is leaf 0, the persona, recomputed from the manifest.
- `iNFT_7857.mintAgent(owner, tokenURI, storageURI, merkleRoot)`.
- The gates before anyone signs:
  - the manifest verifies;
  - the bytes are stored, so a re-bind earns `stored`;
  - a LICENSE is present;
  - the ABIs have been read on chain;
  - a genesis manifest attaches to a token forever.

sAGI never signs, sends or mints. Minting stays the operator's DEFER, and Savante's own `token.status` is
`not_yet_minted`. The contracts live in mindX, a private repository, so check each ABI on chain before relying
on the parameter names above.
