# drAIML 2.0: the interface, and what sAGI takes from it

*Read-only review, 2026-12-11. The live Space (huggingface.co/spaces/PYTHAI/drAIML, served at
pythai-draiml.static.hf.space) was opened in a headless browser at 1280×820 and 390×844. The drAIML agreement
was not accepted, nothing was signed in, and no consultation was sent. Source read: the Space at 308911d; v1 at
github.com/AIMLdr/drAIML. Nothing in either was changed.*

| desktop | phone |
|---|---|
| ![drAIML on a desktop](../img/draiml-space-desktop.png) | ![drAIML on a phone](../img/draiml-space-mobile.png) |

## What is already good

- **Safety is the first thing on the page.** The red "Emergency? Call your local emergency number." in the top
  bar, and "drAIML checks for emergencies first" in the opening line.
- **Honest framing.** "Information only — not a diagnosis" appears both above and below.
- **Clear sections:** Consultation, Evidence search, Models, Datasets, About · Oath. The licence (MIT) and the
  v1 link are in the footer.
- **The reasoning design is strong.** Triage runs on the patient's own words before any model, using phrase
  patterns, so "severe" on its own raises no alarm. The answer is a differential rather than a single diagnosis,
  with red flags and inline citations. It has three modes and a patient/clinician switch.
- A calm, readable visual style: Streamlit, teal on white.

## Room for improvement (most important first)

1. **The emergency line disappears on a phone.** At 390 px the top bar keeps **Donate** and **Sign in** and
   drops "Emergency? Call your local emergency number." The safety message should be the last thing to go, not
   the first. Keep it visible at every width, for example as a full-width strip under the top bar.
2. **A first-time visitor cannot consult without an account or a key.** The default engine is "Hugging Face ·
   Inference Providers / openai/gpt-oss-120b", and the sidebar opens with "Not signed in… sign in… or bring a
   key". The free, private, no-account path (Bonsai-1.7B in the browser, the README's headline) is not offered on
   the first screen. Put one primary button in the main area, "Start a private consultation (runs on your
   computer)", with sign-in as the second choice.
3. **The HF token field is in the patient's way.** A password-style token input sits in the first screenful
   for everyone. Move the source, model, token, temperature, max tokens and evidence passages into an
   "Advanced (clinicians and developers)" expander.
4. **The key choices are hidden on a phone.** The mode (general, physiotherapy, psychotherapy) and "I am a
   patient / clinician" live in the sidebar, which a phone collapses behind "»". Show them as two rows of chips
   above the input box at every width.
5. **Donating competes with consulting.** ❤️ Donate is in the top bar *and* has a sidebar panel ("Help save
   lives… earn SHAMBA LUV"), shown before the consultation settings. In a medical tool, ask for help after the
   person has been helped: one quiet link, or a note after an answer.
6. **An empty first screen.** Below the heading the page is blank. Offer three example questions (one per mode)
   and a one-line "answering with: Bonsai-1.7B · on your computer · private" chip above the input, so a visitor
   knows who is answering before typing.
7. **The input box starts at the bottom edge on a phone.** At 390×844 it is only partly visible. Keep it fully
   visible, or raise the examples so the box sits above the fold.
8. **Low-contrast grey text.** The description and the footer disclaimer are light grey on white. The
   disclaimer is safety text: give it body-text contrast (WCAG AA, 4.5:1).
9. **v1's oath overclaims.** v1's "The Oath of Dr. AIML" promises to act "without error" and to "heal without
   flaw". drAIML 2.0's own prompt has the honest oath ("be honest about uncertainty"). The About · Oath page
   should show v2's.

## What sAGI takes (personas/draiml)

drAIML is a persona in sAGI (`SAGI_PERSONA=draiml`). Its **reasoning requirements are run by the engine**, not
only described in its prompt:

| requirement | where | in sAGI |
|---|---|---|
| triage before any model | `safety.py` red flags (unchanged) | `personas/draiml/engine.py: before()`: the crisis banner is streamed first, and a TRIAGE ALERT goes to the model |
| modes and audience | `consult.py` MODES (unchanged) | `DRAIML_MODE`, `DRAIML_AUDIENCE` |
| the consultation prompt and oath | `prompt_v2.txt` (unchanged) | the persona's `system_prompt` |
| the disclaimer | every answer | `after()` appends it |
| no self-edits during a consultation | (not in drAIML) | `SELF_EDIT = False`: the engine never routes a patient's words to the selfcoder |
| evidence retrieval (RAG) | the Space's index | **not run in sAGI**: the model is told to mark general knowledge as such |
| the Hippocratic review of the answer | `consult.review` → `safety.validate` | `after()`: drAIML's own principle checks (`ported/`, unchanged), **plus** checks of drAIML's prompt rules. v1's scores almost never fall below their bar, which is why the prompt-rule checks were added. It flags; it never calls an answer safe |
| the compact prompt for small models | `consult._prepare_compact` | `before()`: the same prompt (unchanged) for models of 3B parameters or fewer (`DRAIML_COMPACT`) |
| Socratic: ask before concluding | the prompt; v1 `socratic.py` | `before()` gives the model the person's earlier statements (in memory only); `after()` asks about onset, severity and who it affects when they are missing. v1's `socratic.py` is not run: it writes to disk and loops the model |

![drAIML as a persona in sAGI, with the triage banner first](../img/sagi-draiml-triage.png)

*Captured 2026-12-11. sAGI ran with `SAGI_PERSONA=draiml` on Bonsai-1.7B served locally by sAGIML/bankML, and
was sent "I have crushing chest pain spreading to my left arm and I feel sweaty".*

The engine's part worked as specified:
- the triage banner came first;
- the answer used drAIML's headings;
- the disclaimer closed it;
- the reply is labelled `draiml`.

**The model's own advice was poor.** It suggested rest, water and cold compresses for what may be a heart attack.
This is why the banner comes from the engine and not from the model. It is also why a small local model is a
convenience, not a clinician. sAGI has not graded any carrier for medical consultation; use a capable model for
anything real.
