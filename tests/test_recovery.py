"""ROADMAP step 1 (F1, F2): recovery never deletes a release and never moves master.

Runs on a throwaway clone so the real checkout is never reset. The clone gets this
working tree's kernel/ and body/ (so uncommitted changes are what is tested), a
release tag on top, then a self-edit after it. Needs git and gitmind installed.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
ENV.pop("GITMIND_ALLOW_HARD", None)


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, env=ENV, capture_output=True, text=True,
                          check=True).stdout.strip()


@pytest.fixture()
def clone(tmp_path):
    pytest.importorskip("gitmind")
    if subprocess.run(["git", "-C", str(ROOT), "rev-parse", "state0"], capture_output=True).returncode:
        pytest.skip("needs the state0 tag (a clone of the sAGI repository)")
    repo = tmp_path / "sagi"
    git(tmp_path, "clone", "-q", str(ROOT), str(repo))
    for d in ("kernel", "body"):
        shutil.rmtree(repo / d)
        shutil.copytree(ROOT / d, repo / d, ignore=shutil.ignore_patterns("__pycache__"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", "test: working tree")
    git(repo, "tag", "-a", "v9.9.9", "-m", "test release")
    (repo / "body" / "sandbox_target.py").write_text('VERSION = 2\n')
    git(repo, "commit", "-qam", "sAGI self-edit: sandbox_target.py")
    return repo


def older_than_release(repo):
    """The root commit: older than the fixture's v9.9.9 release in any clone, including the public
    repository, whose history starts at one exported commit (no v0.0.3 there)."""
    return git(repo, "rev-list", "--max-parents=0", "HEAD").splitlines()[-1]


def bridge(repo, code):
    """Run `code` against the clone's own kernel.gitmind_bridge; return its JSON."""
    prog = ("import json, os\nfrom kernel import gitmind_bridge as gm\n" + code +
            "\nprint(json.dumps(out))")
    r = subprocess.run([sys.executable, "-c", prog], cwd=repo, env=ENV,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_state0_follows_the_release(clone):
    out = bridge(clone, "out = {'s0': gm.mark_state0(), 'rel': gm.release_sha(), 'tag': gm.release_tag()}")
    assert out["tag"] == "v9.9.9"
    assert out["s0"] == out["rel"]


def test_return_to_state0_keeps_release_files_and_master(clone):
    master_before = git(clone, "rev-parse", "master")
    out = bridge(clone, "out = gm.return_to_state0(hard=True); "
                        "out['env_after'] = os.environ.get('GITMIND_ALLOW_HARD')")
    assert out["ok"], out
    for f in ("LICENSE", "VERSION", "install.sh", "requirements.txt", ".claude/skills/sagi/SKILL.md"):
        assert (clone / f).exists(), f"{f} removed by return to state0"
    assert (clone / "body" / "sandbox_target.py").read_text() != 'VERSION = 2\n'   # self-edit undone
    assert git(clone, "rev-parse", "master") == master_before                     # master untouched
    assert git(clone, "rev-parse", "--abbrev-ref", "HEAD").startswith("sagi/restore-")
    assert out["env_after"] is None                                                # F2


def test_jump_older_than_release_is_refused(clone):
    old = older_than_release(clone)
    out = bridge(clone, f"out = gm.change_state('{old}')")
    assert not out["ok"] and "older than release" in out["error"]
    assert (clone / "LICENSE").exists() and (clone / "VERSION").exists()


def test_explicit_pre_release_reset_is_possible_and_scoped(clone):
    old = older_than_release(clone)
    out = bridge(clone, f"out = gm.rollback_to('{old}', hard=True, allow_pre_release=True); "
                        "out['env_after'] = os.environ.get('GITMIND_ALLOW_HARD')")
    assert out["ok"], out
    assert out["env_after"] is None
    assert git(clone, "rev-parse", "master") != git(clone, "rev-parse", "HEAD")   # master kept


def test_failed_branch_switch_refuses_and_keeps_master(clone):
    git(clone, "branch", "sagi")                     # refs/heads/sagi blocks refs/heads/sagi/*
    master_before = git(clone, "rev-parse", "master")
    out = bridge(clone, "out = gm.return_to_state0(hard=True)")
    assert not out["ok"] and "could not switch" in out["error"], out
    assert git(clone, "rev-parse", "--abbrev-ref", "HEAD") == "master"
    assert git(clone, "rev-parse", "master") == master_before


def test_restore_branch_is_never_reused(clone):
    first = bridge(clone, "out = gm.return_to_state0(hard=True)")
    (clone / "body" / "sandbox_target.py").write_text('VERSION = 3\n')
    git(clone, "commit", "-qam", "self-edit on the restore branch")
    kept = git(clone, "rev-parse", "HEAD")
    git(clone, "checkout", "-q", "master")
    second = bridge(clone, "out = gm.return_to_state0(hard=True)")
    assert first["ok"] and second["ok"] and first["branch"] != second["branch"], (first, second)
    assert git(clone, "rev-parse", first["branch"]) == kept     # earlier commit still on its branch


def test_soft_rollback_older_than_release_is_refused(clone):
    old = older_than_release(clone)
    head = git(clone, "rev-parse", "HEAD")
    out = bridge(clone, f"out = gm.rollback_to('{old}', hard=False)")
    assert not out["ok"] and "older than release" in out["error"]
    assert git(clone, "rev-parse", "HEAD") == head and (clone / "LICENSE").exists()
