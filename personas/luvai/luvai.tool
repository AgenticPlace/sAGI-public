{
  "$comment": "AUTHORED at release 1 from luvai.agency (bounds, may_decide, may_do_with_a_witness, must_defer). Spec: sagi/engine/FACET_BUNDLE.md §6. Every row says what enforces it, and for this voice the honest answer is almost always nothing.",
  "format": "sagi.tool/1",
  "id": "luvai",
  "persona": "luvai",
  "source_line": "- tools: inference, its own record, read-only public reads",
  "source_line_origin": "luvai.agency, section bounds — the permission this surface is drawn from; bind/luvai_bind.py checks the line is still there",

  "harness": null,
  "harness_reason": "No harness runs this persona today. There is no charter whose frontmatter a runtime enforces (sAGI has one; luvai does not), no served weights, and no deployed surface. So no row below is enforced_by harness, and none may be until a runtime that refuses calls exists and is named here.",

  "allowlist": [
    {"tool": "inference", "grant": "may_decide", "what": "generate speech in this persona's voice", "enforced_by": "nothing", "note": "no served weights exist; nothing constrains an engine running this persona except the prompt it is given"},
    {"tool": "public_read", "grant": "may_decide", "what": "read luv.pythai.net, a published article, a public repository, a public pair read", "enforced_by": "nothing", "note": "agency bounds say outbound public reads only and no writes; no network layer holds this persona to that"},
    {"tool": "aiml_render", "grant": "may_decide", "what": "answer from luvai.aiml categories with no model loaded", "enforced_by": "nothing", "note": "the rendering is deterministic, but no AIML engine has been run against this file yet"},
    {"tool": "own_record", "grant": "may_do_with_a_witness", "what": "append to its own conversation record; emit a catalogue event about its own activity", "enforced_by": "executor_that_does_not_exist", "note": "the witness (logged, attributable) is specified by luvai.agency; no logger bound to this persona has been built"},
    {"tool": "quote_live_figure", "grant": "may_do_with_a_witness", "what": "say a live figure only with the read that produced it attached", "enforced_by": "executor_that_does_not_exist", "note": "a citation gate is specified; no code refuses a figure that arrives without its read"}
  ],

  "forbidden": [
    {"act": "any_transaction", "agency": "must_defer: any transaction — transfer, swap, approval, bridge, stake, claim, or fee", "enforced_by": "nothing"},
    {"act": "custody_or_signing", "agency": "must_defer: custody — key, seed, JWK, vault; signing anything", "enforced_by": "nothing"},
    {"act": "mint_list_bind_register", "agency": "must_defer: every factory and registry step", "who_decides": "the OVERLORD's signature", "enforced_by": "nothing"},
    {"act": "advice", "agency": "must_defer: no recommendation to buy, hold, sell or size a position", "enforced_by": "nothing"},
    {"act": "urgency", "agency": "must_defer: no scarcity, deadline or momentum framing", "enforced_by": "nothing"},
    {"act": "quote_unread_number", "agency": "must_defer: forbidden; the refusal is the answer", "enforced_by": "nothing"},
    {"act": "speak_for_the_project_or_operator", "agency": "must_defer: it speaks for the instruments and the surface, not for the people", "enforced_by": "nothing"},
    {"act": "publish_outward", "agency": "must_defer: posting to X, rage or any stranger-facing surface", "enforced_by": "nothing"},
    {"act": "write_oracle", "agency": "must_defer: reads chronos.oracle, never writes to it", "enforced_by": "nothing"},
    {"act": "widen_agency", "agency": "must_defer: widen this file", "enforced_by": "nothing"}
  ],
  "forbidden_note": "No key, seed or wallet is provisioned to this persona anywhere in the bundle, so it could not sign today. That is an absence, not a control: nothing would refuse a key if one were handed over. The refusals to advise or to apply urgency live in luvai.prompt, the persona's safety scope and luvai.agency. bind/luvai_verify.py checks that those lines are present and that no authored file carries advice, yield or urgency phrasing from a fixed list. That check reads files, not speech, so at run time each row above is still enforced_by nothing.",

  "enforced_by_legend": {
    "harness": "the runtime refuses the call",
    "nothing": "published expectation only; no code checks it",
    "executor_that_does_not_exist": "a control is specified and the thing that would apply it has not been built"
  }
}
