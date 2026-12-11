"""kernel.selfcoder — the self-modification loop (PROTECTED).

    input → LLM generates a new body file
          → static gates (size, syntax)
          → candidate written to an isolated iteration dir (live file untouched)
          → isolated import + INVARIANT smoke test + LLM critique
          → governor gate (auto-apply body edits; approval for capability-expanding)
          → backup + write live + re-validate → git commit  (rollback point)
          → on ANY failure: restore original, journal, report

The loop can only ever touch body/ (enforced by kernel.sandbox); it can never
edit the kernel or lose the input/output invariant (enforced by kernel.invariant).
"""
from __future__ import annotations

import difflib
import re
import time
from pathlib import Path
from typing import Dict, Optional

from kernel import invariant, journal, rollback
from kernel.governor import Governor
from kernel.paths import ITERATIONS_DIR, PROMPTS_DIR
from kernel.sandbox import (SandboxViolation, check_size, isolated_import,
                            resolve_body_target, syntax_ok)

_CRITIQUE_THRESHOLD = 0.6


def _now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _strip_fences(text: str) -> str:
    if not text:
        return ""
    m = re.search(r"```(?:python)?\s*([\s\S]*?)```", text)
    return (m.group(1) if m else text).strip()


class SelfCoder:
    def __init__(self, mind):
        self.mind = mind
        self.governor = Governor()
        self.journal = journal
        self.gitmind = None          # set by runtime; permanence + rollback ledger
        self.remember = True         # off = "forget": self-edits are not recorded into durable context
        self.auto_backup = True      # when remembering, bundle+replicate after each applied self-edit
        self.threshold = _CRITIQUE_THRESHOLD
        self.governor.on_apply = self._apply_pending
        self.governor.on_reject = self._reject_pending

    # ---- public: called by the UI on a self-modify intent -----------------
    async def run(self, prompt: str) -> Dict:
        import asyncio
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._pipeline, prompt)

    # ---- the pipeline (runs in an executor thread) ------------------------
    def _pipeline(self, prompt: str) -> Dict:
        if not self.governor.enabled:
            return {"applied": False, "reason": "self-coding is disabled (kill switch off)"}
        try:
            target = self._pick_target(prompt)
        except SandboxViolation as e:
            return {"applied": False, "reason": str(e)}

        basename = target.name
        original = target.read_text(encoding="utf-8")

        new_code = self._generate(prompt, basename, original)
        if not new_code:
            return self._reject(basename, "codegen produced nothing (no LLM / empty output)")
        if new_code.strip() == original.strip():
            return self._reject(basename, "no change produced")

        # static gates (candidate not yet near the live file)
        try:
            check_size(new_code)
        except SandboxViolation as e:
            return self._reject(basename, str(e))
        ok, msg = syntax_ok(new_code, basename)
        if not ok:
            return self._reject(basename, msg)

        # isolated validation
        cand = ITERATIONS_DIR / f"{target.stem}_{int(time.time()*1000)}.py"
        cand.write_text(new_code, encoding="utf-8")
        ok, msg = isolated_import(cand)
        if not ok:
            return self._reject(basename, f"isolated import failed: {msg}")
        ok, msg = invariant.check(basename, cand)
        if not ok:
            return self._reject(basename, msg)

        score = self._critique(prompt, basename, new_code)
        if score is not None and score < self.threshold:
            return self._reject(basename, f"critique {score:.2f} < threshold {self.threshold}")

        diff = self._diff(original, new_code, basename)

        # governor gate
        if self.governor.classify_change(original, new_code) == "approval":
            self.governor.enqueue({"target": basename, "path": str(target),
                                   "candidate": new_code, "original": original,
                                   "diff": diff, "why": "capability-expanding"})
            journal.write({"time": _now(), "status": "pending_approval", "target": basename})
            return {"pending_approval": True, "target": basename, "diff": diff}

        return self._apply(target, basename, original, new_code, diff, score)

    # ---- apply / reject ---------------------------------------------------
    def _apply(self, target: Path, basename: str, original: str,
               new_code: str, diff: str, score: Optional[float]) -> Dict:
        rollback.backup_file(target)
        target.write_text(new_code, encoding="utf-8")
        ok, msg = isolated_import(target)          # re-validate the LIVE file
        if not ok:
            rollback.restore_file(target, original)  # auto-rollback
            return self._reject(basename, f"post-write validation failed, restored: {msg}")
        commit = rollback.commit(f"sAGI self-edit: {basename}", paths=[target]) or "?"
        journal.write({"time": _now(), "status": "applied", "target": basename,
                       "commit": commit, "critique": score})
        # durable memory (gitmind) only when remembering; off = forgotten from context
        if self.gitmind is not None and self.remember:
            try:
                self.gitmind.snapshot()              # record the advance in the permanent ledger
                if self.auto_backup:
                    self.gitmind.backup_sync()       # durable bundle per self-edit
            except Exception:
                pass
        return {"applied": True, "target": basename, "commit": commit, "diff": diff}

    def _reject(self, basename: str, reason: str) -> Dict:
        journal.write({"time": _now(), "status": "rejected", "target": basename, "reason": reason})
        return {"applied": False, "reason": reason, "rolled_back": True}

    def _apply_pending(self, item: Dict) -> Dict:
        return self._apply(Path(item["path"]), item["target"], item["original"],
                           item["candidate"], item.get("diff", ""), None)

    def _reject_pending(self, item: Dict) -> None:
        journal.write({"time": _now(), "status": "rejected_by_human", "target": item.get("target")})

    # ---- helpers ----------------------------------------------------------
    def _pick_target(self, prompt: str) -> Path:
        p = (prompt or "").lower()
        m = re.search(r"body/([\w/]+\.py)", p)
        if m:
            return resolve_body_target(m.group(1))
        # appearance → the small theme file (fast, reliable full-file rewrite)
        if any(w in p for w in ("background", "colour", "color", "theme", "font",
                                "dark mode", "light mode", "palette", "styling", "css")):
            return resolve_body_target("theme.py")
        if any(w in p for w in ("mind", "reason", "classif", "answer", "route")):
            return resolve_body_target("mind.py")
        return resolve_body_target("ui.py")     # default: the interface

    def _generate(self, prompt: str, basename: str, original: str) -> str:
        coder = self.mind.coder()
        if coder is None:
            return ""
        engine = getattr(self.mind, "engine_system", None)       # never the persona prompt
        system = (getattr(self.mind, "system", "") or "") if engine is None else engine
        tmpl = (PROMPTS_DIR / "codegen.md").read_text(encoding="utf-8")
        filled = tmpl.format(directive=prompt, target=basename, original=original)
        if system:
            filled = f"{system}\n\n---\n{filled}"   # sAGI context for the coder
        return _strip_fences(coder.generate_response(filled))

    def _critique(self, prompt: str, basename: str, candidate: str) -> Optional[float]:
        coder = self.mind.coder()
        if coder is None:
            return None
        tmpl = (PROMPTS_DIR / "critique.md").read_text(encoding="utf-8")
        try:
            out = coder.generate_response(
                tmpl.format(directive=prompt, target=basename, candidate=candidate)) or ""
        except Exception:
            return None
        m = re.search(r"FINAL_SCORE:\s*(\d*\.?\d+)", out)
        if m:
            return max(0.0, min(1.0, float(m.group(1))))
        for n in reversed(re.findall(r"\d*\.?\d+", out)):
            v = float(n)
            if 0.0 <= v <= 1.0:
                return v
        return None  # unparseable → defer to the hard gates (fail-soft)

    def _diff(self, original: str, new_code: str, basename: str) -> str:
        return "".join(difflib.unified_diff(
            original.splitlines(keepends=True), new_code.splitlines(keepends=True),
            fromfile=f"a/{basename}", tofile=f"b/{basename}"))[:4000]
