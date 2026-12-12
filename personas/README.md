# personas/: who the sAGI engine can speak as

sAGI is the engine. A `.persona` is an identity the engine carries in its prompt. Savante is one of them.
With no persona chosen, sAGI speaks as itself.

```bash
SAGI_PERSONA=suntsu .venv/bin/python run.py   # or use the persona menu in the header
python -c "import personas; print(personas.names())"
```

`registry.json` is the list: name, file, kind, **source repo@commit**, licence, visibility, and where its THOT
manifest comes from. `personas/__init__.py` loads it (`names`, `load`, `prompt_for`).

| persona | kind | source | licence | THOT |
|---|---|---|---|---|
| savante | officer: read-only review | cryptoAGI/savante@b64f314 | MIT | published (generation 10) |
| draiml | open healthcare consultation; its reasoning requirements run in the engine (`engine.py`) | PYTHAI/drAIML Space @308911d (prompt, red flags, modes unchanged); persona file authored here | MIT | bound by sAGI |
| jaimla | the machine-learning agent | cryptoAGI/jaimla@8b57ccf | MIT | published (generation 1) |
| luvai | translator: emotonomics → LUV, SCIEN·TIFIC | cryptoAGI/luvai@0c1eef7 | MIT | published (generation 1) |
| bankml | engine: bankML as itself; it knows [its thesis](https://rage.pythai.net/bankml-thesis/) | cryptoAGI/bankml@ad0a68e | MIT OR Apache-2.0 | bound by sAGI (generation 2) |
| mindx | mindX, full identity | cryptoAGI/bankml@87e5f8f | MIT OR Apache-2.0 | bound by sAGI |
| mindx-web | mindX, browser build (system_prompt only) | cryptoAGI/bankonOSML@c97c54e (private) | MIT OR Apache-2.0 | bound by sAGI |
| browseml | engine: browseML's FAQ voice | cryptoAGI/bankonOSML@c97c54e (private) | MIT OR Apache-2.0 | bound by sAGI |
| **suntsu** | warlord executive of the dictator-mode DAIO; Doctrine Gate in council mode | **authored here** from cryptoAGI/daio@9413f9b (private) | BANKON, All Rights Preserved | bound by sAGI |
| ceo, cfo, ciso, clo, coo, cpo, cro, cto | the DAIO boardroom | cryptoAGI/daio@9413f9b (private) | BANKON, All Rights Preserved (daio declares none; owner's decision) | bound by sAGI |

Every file is copied **byte for byte** from the commit named, except `suntsu/SunTsu.persona`, which is written
here. The three published bundles keep their own `LICENSE`.

## drAIML

The persona is drAIML 2.0's consultation prompt, unchanged. **Its reasoning requirements run in the engine,**
not only in the prompt: `engine.py` implements a hook contract that any persona may declare in the registry
(`"engine": "<module>"`).

**`before(text, session, model)`, before any model:**
- red-flag triage. On a match, the crisis banner comes first and a TRIAGE ALERT goes to the model;
- the mode (`DRAIML_MODE`) and audience (`DRAIML_AUDIENCE`);
- drAIML 2.0's **compact prompt** for models of 3B parameters or fewer (`DRAIML_COMPACT=auto|1|0`). It replaces
  the whole system prompt, as drAIML does for Bonsai-1.7B;
- **Socratic premises**: what the person said earlier in this consultation. By default these are held in memory
  only, and cleared when the persona changes.
- **A .patient's memory**, opt-in with `DRAIML_PATIENT=<label>`. The consultation is held for that patient
  (`kernel/conversation_memory.py`):
  - every turn goes to the patient's `.memory`;
  - `.history` is derived from it;
  - both are committed to the patient's own git repository, with a gitmind ledger, under
    `~/.local/share/sagi/patients/<label>/`.

  A new session starts from the patient's `.history`. That folder is outside the sAGI repository, refuses a git
  remote, is never sent to storage, and is owner-only. A label is a local name, never a real name.

  **What leaves the machine:** the patient's earlier statements go into the system prompt of each answer, so
  they are sent to whichever model is configured. With a local engine (sAGIML / bankML, Ollama on this machine)
  nothing leaves; with a cloud provider (OpenAI, Groq, Together, Anthropic, Ollama Cloud) that provider receives
  them. `DRAIML_PATIENT` is for one person on a loopback sAGI: when `SAGI_HOST` is not loopback, sAGI serves every
  visitor from one Mind, so drAIML refuses to keep a patient record and says so. An emergency turn is recorded
  but not carried into later sessions.

**`after(answer, pre, session)`, after the model:**
- **Socratic questions** for what the person has not said yet: onset, severity, who it affects. At most three,
  never asked twice, never during an emergency;
- the **Hippocratic review**: drAIML's own principle checks (`ported/`, copied unchanged), plus checks of
  drAIML's prompt rules:
  - no single diagnosis stated as certain;
  - nothing that discourages seeing a clinician;
  - no medicine changes;
  - no dose outside the usual over-the-counter range;
  - emergency care named when triage fired.

  The review flags; it never rewrites, and it never calls an answer safe;
- the disclaimer.

**`SELF_EDIT = False`**: while drAIML consults, nothing the person types is routed to the selfcoder.

`engine.py` is bound as the custom THOT facet `x-sagi.engine` from generation 2, so the safety-bearing code is
part of drAIML's identity. drAIML's evidence retrieval stays in the Space for now; sAGI's RAGE comes next. See [docs/reviews/drAIML-ui.md](../docs/reviews/drAIML-ui.md).

## SunTsu

The daio repository's `AgenticPlace/SunTsu.persona` is an empty file. `suntsu/SunTsu.persona` completes it from
these daio sources: `agents/boardroom/ceo.persona` and `ceo.agent` (the executive), `tools/warchest/suntsu.agent`
(the Art of War doctrine), `AgenticPlace/agents/suntsu/persona.json` (the Doctrine Gate), `daio/agents/agent_map.json`
(the id `suntsu_dojo` in `core_command`) and `daio/governance/dojo.py` (ranks).

- **Basis.** daio's `UniversalDAIO.sol` defines the dictator stage (`GovernanceStage.DICTATOR`: single admin
  control, the CEO as admin, voting threshold 100%, evolving on to MARRIAGE). SunTsu as that dictator, and the
  rules for granting, ending and extending the mode, are authored here and labelled so in the persona
  (`source.authored_here`). Its authority is conditional: `authority.held_now` is advisory.
- **Boardroom.** In **dictator mode** SunTsu chairs the CEO and the seven soldiers. It reads their weighted
  votes and dissent, decides alone, and records every order before it executes. In **council mode** the 0.666
  supermajority decides, and SunTsu advises as the Doctrine Gate: it refuses any directive that has no retreat.
- **Dojo.** Dictator mode requires the *sovereign* rank (50001+). `rank_held` is `null`, because reputation is
  earned in the Dojo, never asserted in a file. Until the Dojo records a rank, SunTsu only advises.
- **Bounds.** SunTsu cannot amend the Constitution. The operator can end dictator mode or halt it at any time.
  A DEFER from Savante holds the session. SunTsu never moves funds or keys on its own signature, and deception
  is for attackers only, never for the operator or the record. Only the operator or a constitutional vote can
  grant dictator mode, and SunTsu may never extend it.

## THOT, with or without an iNFT

- **published**: the bundle's own `*.thot.json`, verified byte for byte: `python -m thot verify personas/savante/savante.thot.json --root personas/savante`.
- **bound by sAGI**: `tools/bind_personas.py` writes a generation-1 `sagi.thot_manifest/1` per persona. It
  uses bundle id `sagi.<name>` and the locator `github.com/AgenticPlace/sAGI@<commit>`; the persona is present
  and every other facet is absent, each with its reason. `python tools/bind_personas.py --check` verifies them all.
- **iNFT, optional**: `python -m thot inft-plan <manifest> --root <dir> [--owner 0x… --token-uri … --storage-uri …]`
  prints an **unsigned** plan (`issueTHOT4096`, `mintAgent`). sAGI never signs, sends or mints anything. See [docs/personas.md](../docs/personas.md).

## Skipped

- daio `AgenticPlace/SunTsu.persona`: empty (0 bytes). It is completed here instead.

Licences: the daio personas declared none, so the owner placed them, with SunTsu, under the BANKON License,
All Rights Preserved ([LICENSE](../LICENSE)). The published bundles keep MIT, bankml and mindx keep MIT OR
Apache-2.0, and mindx-web and browseml keep MIT OR Apache-2.0 from bankonOSML. Every persona now has stated terms.
