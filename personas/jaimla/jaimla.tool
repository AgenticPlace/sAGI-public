{
  "$comment": "AUTHORED for the jaimla bundle from jaimla.agency (may_decide, may_do_with_a_witness, must_defer, bounds). Spec: sagi engine/FACET_BUNDLE.md §6. Every row says what enforces it, and for Jaimla the honest answer is that nothing does yet.",
  "format": "sagi.tool/1",
  "id": "jaimla",
  "officer": "Jaimla",

  "harness": null,
  "harness_reason": "No harness hosts Jaimla. There are no served weights (jaimla.agency), no Claude Code charter, and no runtime that receives a tool call as Jaimla. So no row below is enforced_by harness, and NO ROW IN THIS FILE IS A CONTROL.",

  "allowlist": [
    {"tool": "local_inference", "scope": "language, audio recognition, vision, recommendation, multi-prompt chains, on the user's device", "enforced_by": "executor_that_does_not_exist", "source": "jaimla.agency may_decide; bounds.tools"},
    {"tool": "public_read", "scope": "outbound reads of public endpoints only: the node's /insight/* JSON, a public repository, a published article", "enforced_by": "executor_that_does_not_exist", "source": "jaimla.agency may_decide; bounds.network"},
    {"tool": "own_record_append", "scope": "one line per exchange, appended, attributable", "enforced_by": "executor_that_does_not_exist", "source": "jaimla.agency may_do_with_a_witness"},
    {"tool": "catalogue_event", "scope": "an event about its own activity, logged and attributable", "enforced_by": "executor_that_does_not_exist", "source": "jaimla.agency may_do_with_a_witness"},
    {"tool": "read_only_verification", "scope": "request tests, a git read or a grep from a read-only tool", "enforced_by": "executor_that_does_not_exist", "source": "jaimla.agency may_do_with_a_witness"}
  ],
  "allowlist_note": "These are the tools jaimla.agency permits. The agency specifies the bound; the runtime that would apply it — load the agency, refuse anything outside it — has not been built, because nothing runs as Jaimla yet. That is exactly `executor_that_does_not_exist`, and it is not a control.",

  "forbidden": [
    {"act": "mint", "enforced_by": "executor_that_does_not_exist", "source": "jaimla.agency must_defer", "note": "the OVERLORD's signature"},
    {"act": "list", "enforced_by": "executor_that_does_not_exist", "source": "jaimla.agency must_defer", "note": "offerOnAgenticPlace; a publication decision"},
    {"act": "bind", "enforced_by": "executor_that_does_not_exist", "source": "jaimla.agency must_defer", "note": "bindBankonVault, bindAgentId; a treasury act"},
    {"act": "register", "enforced_by": "executor_that_does_not_exist", "source": "jaimla.agency must_defer", "note": "any ERC-8004 registry write"},
    {"act": "spend_or_move_value", "enforced_by": "executor_that_does_not_exist", "source": "jaimla.agency must_defer"},
    {"act": "custody", "enforced_by": "executor_that_does_not_exist", "source": "jaimla.agency must_defer", "note": "no key, seed, JWK or vault access exists for Jaimla. That absence is a fact about today, not a control: nothing would refuse a key if one were handed over."},
    {"act": "publish_outward", "enforced_by": "executor_that_does_not_exist", "source": "jaimla.agency must_defer"},
    {"act": "deploy_or_restart", "enforced_by": "executor_that_does_not_exist", "source": "jaimla.agency must_defer"},
    {"act": "financial_advice_or_price_claim", "enforced_by": "nothing", "source": "jaimla.agency must_defer; jaimla.persona safety.scope", "note": "a refusal written in text a model reads. No code checks what Jaimla says."},
    {"act": "speak_for_another_persona", "enforced_by": "nothing", "source": "jaimla.agency must_defer", "note": "a published expectation; no code checks it"},
    {"act": "widen_agency", "enforced_by": "nothing", "source": "jaimla.agency must_defer", "note": "the agency is granted from outside; nothing prevents an edit to the file except that the edit moves this bundle's root, which a stranger can see"}
  ],
  "forbidden_note": "Acts are `executor_that_does_not_exist`: the agency specifies the refusal, and the runtime gate that would read jaimla.agency before an act has not been built. Speech rules are `nothing`: they live in text only. mindX ollywoo/irecto.js pattern-matches staged beat lines for act verbs and defaults to deny when it has no agency (irecto.js:35-38). That filters what a scene SAYS on the set. It is not a gate on what an actor DOES, and this file does not count it as one. This author read that code and did not run it.",

  "grants": {
    "mechanism": "iNFT_7857.authorizeUsage(tokenId, executor, permissions, expiresAt) — nothing is minted, so there is no tokenId",
    "mask": [],
    "mask_reason": "no bit vocabulary is defined for Jaimla, and none is invented. A bitmap the chain stores and nobody reads would be `nothing` in every row.",
    "forbidden": [],
    "forbidden_reason": "the forbidden set is the `forbidden` array above, taken from jaimla.agency; it is not restated as bits",
    "published_expectation_not_control": true
  },

  "enforced_by_legend": {
    "harness": "the runtime refuses the call",
    "nothing": "published expectation only; no code checks it",
    "executor_that_does_not_exist": "a control is specified and the thing that would apply it has not been built"
  },
  "deciding_experiment": "Ship a runtime that serves Jaimla, loads jaimla.agency, refuses every must_defer act and every tool outside the allowlist, and logs the witnessed ones. Then re-grade every row. Until then, read this file as a description of permission, never as a guarantee."
}
