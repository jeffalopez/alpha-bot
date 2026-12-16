"""Security invariants of the workflows and the repo (security review 2026-11, reports/security/2026-11_review.md).

Offline. Each test pins one rule so a later edit can't silently undo it:
- no `${{ ... }}` expression inside a shell `run:` block (script injection: inputs go through env vars);
- every action pinned to a full commit SHA;
- read-only token by default; only jobs that push get `contents: write`, only jobs that dispatch get `actions: write`;
- secrets only ever appear as env values, never in `run:` / `with:`;
- no pull_request_target / pull_request / issue_comment / workflow_run triggers (no fork- or comment-driven runs);
- research-branch code never runs next to a push-capable token;
- only a future live-trade.yml may name the live keys;
- no Alpaca key-shaped strings in tracked files; Settings never prints its keys.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
WORKFLOWS = REPO / ".github" / "workflows"
WF_FILES = sorted(p.name for p in WORKFLOWS.glob("*.yml"))
SHA_PIN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}$")
FORBIDDEN_TRIGGERS = {"pull_request", "pull_request_target", "issue_comment", "workflow_run"}


def _wf(name: str) -> dict:
    return yaml.safe_load((WORKFLOWS / name).read_text())


def _jobs():
    for name in WF_FILES:
        for jid, job in _wf(name)["jobs"].items():
            yield name, jid, job


def test_there_are_workflows_to_check():
    assert {"paper-trade.yml", "monitor.yml", "daylab.yml", "optional.yml"} <= set(WF_FILES)


@pytest.mark.parametrize("name", WF_FILES)
def test_no_expressions_inside_run_blocks(name):
    for jid, job in _wf(name)["jobs"].items():
        for s in job.get("steps", []):
            assert "${{" not in s.get("run", ""), f"{name}:{jid}:{s.get('name')}: pass it through env instead"


@pytest.mark.parametrize("name", WF_FILES)
def test_every_action_is_pinned_to_a_commit_sha(name):
    for jid, job in _wf(name)["jobs"].items():
        for s in job.get("steps", []):
            if "uses" in s:
                assert SHA_PIN.match(s["uses"]), f"{name}:{jid}: {s['uses']} is not pinned to a 40-hex commit SHA"


@pytest.mark.parametrize("name", WF_FILES)
def test_no_untrusted_triggers(name):
    on = _wf(name)[True]                       # PyYAML reads `on:` as True
    assert not FORBIDDEN_TRIGGERS & set(on if isinstance(on, dict) else [on])


@pytest.mark.parametrize("name", WF_FILES)
def test_least_privilege_token(name):
    wf = _wf(name)
    assert wf["permissions"] == {"contents": "read"}, "workflow default must be read-only"
    for jid, job in wf["jobs"].items():
        perms = job.get("permissions")
        assert isinstance(perms, dict), f"{name}:{jid} must declare its own permissions"
        runs = " ".join(s.get("run", "") for s in job.get("steps", []))
        # the shared push scripts run git push (paper-reports; release.yml's tag-only promote)
        pushes = "git push" in runs or "push_paper_reports.sh" in runs or "promote_release.sh" in runs
        assert (perms.get("contents") == "write") == pushes, f"{name}:{jid}: contents: write iff it pushes"
        assert perms.get("actions") != "write" or "--dispatch" in runs, f"{name}:{jid}: actions: write only to dispatch"
        assert set(perms) <= {"contents", "actions"}, f"{name}:{jid}: unexpected scopes {perms}"


def _strings(x, path=()):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _strings(v, (*path, k))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _strings(v, (*path, i))
    elif isinstance(x, str):
        yield path, x


@pytest.mark.parametrize("name", WF_FILES)
def test_secrets_only_as_env_values(name):
    for path, s in _strings(_wf(name)):
        if "secrets." in s or "secrets[" in s:
            assert len(path) >= 2 and path[-2] == "env", f"{name}: secret used outside an env mapping at {path}"


def test_research_branch_code_never_runs_with_a_push_token():
    if "research-run.yml" not in WF_FILES:
        pytest.skip("no research-run.yml")
    jobs = _wf("research-run.yml")["jobs"]
    for jid, job in jobs.items():
        steps = job["steps"]
        branch_checkout = [s for s in steps if "inputs.ref" in str(s.get("with", {}).get("ref", ""))]
        runs_code = any("pip install" in s.get("run", "") or "python -m" in s.get("run", "") for s in steps)
        if branch_checkout and runs_code:
            assert job["permissions"].get("contents") == "read", jid
            for s in steps:
                if s.get("uses", "").startswith("actions/checkout"):
                    assert s["with"].get("persist-credentials") is False, f"{jid}: checkout must not persist the token"
        if job["permissions"].get("contents") == "write":
            assert not runs_code and not any("pip install" in s.get("run", "") for s in steps), jid


def test_only_live_trade_workflow_may_name_live_keys():
    for name in WF_FILES:
        if name != "live-trade.yml":
            assert "ALPACA_LIVE_" not in (WORKFLOWS / name).read_text(), name


def test_paper_workflows_hardcode_paper_mode():
    for name in WF_FILES:
        if name != "live-trade.yml":
            assert _wf(name)["env"]["TRADING_MODE"] == "paper", name


KEY_SHAPE = re.compile(rb"\b(?:PK|AK)[A-Z0-9]{16,}\b")


def test_no_alpaca_key_shaped_strings_in_tracked_files():
    try:
        files = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z"], capture_output=True, check=True,
                               timeout=60).stdout.split(b"\0")
    except (OSError, subprocess.SubprocessError):
        pytest.skip("git not available")
    hits = []
    for f in files:
        p = REPO / f.decode()
        if not f or not p.is_file() or p.stat().st_size > 5_000_000:
            continue
        if KEY_SHAPE.search(p.read_bytes()):
            hits.append(f.decode())                     # the path only, never the matched value
    assert not hits, f"key-shaped strings in {hits}"


def test_settings_repr_never_shows_keys():
    from alpha_bot.config import load_settings

    s = load_settings({"ALPACA_API_KEY": "KEYVALUE123", "ALPACA_SECRET_KEY": "SECRETVALUE456"})
    for text in (repr(s), str(s), f"{s}"):
        assert "KEYVALUE123" not in text and "SECRETVALUE456" not in text
    assert s.api_key == "KEYVALUE123"                   # still usable


# ---------------------------------------------------------------------------------- review 2026-11-02 (night batch)
SECRET_NAME = re.compile(r"secrets(?:\.([A-Z0-9_]+)|\[matrix\.(key_env|secret_env)\])")
KEYLESS_JOBS = {("paper-trade.yml", "gate"), ("daylab.yml", "gate"), ("monitor.yml", "selftest"),
                ("release.yml", "workflows"), ("release.yml", "tests"), ("release.yml", "promote")}


# The read-only GitHub token the minute guard uses to count the other repos' Actions minutes (2026-12-14). It is not
# a broker key, so the key-pair rules below don't count it; it has its own rule: it reaches only the budget command.
ACCOUNT_TOKEN = "ACCOUNT_ACTIONS_TOKEN"


def _secret_refs(x) -> set[str]:
    """Broker / data keys referenced anywhere in x (the minute guard's read-only GitHub token excluded)."""
    out = set()
    for _path, s in _strings(x):
        for m in SECRET_NAME.finditer(s):
            out.add(m.group(1) or f"matrix.{m.group(2)}")
    return out - {ACCOUNT_TOKEN}


def test_account_actions_token_reaches_only_the_budget_guard():
    """ACCOUNT_ACTIONS_TOKEN (read-only Actions + Metadata, all repos) sits only in a step env, under its own name,
    in a step that runs one command: `python -m alpha_bot.ops.budget`. Never workflow- or job-wide, never in a run."""
    ref = "${{ secrets." + ACCOUNT_TOKEN + " }}"
    holders = 0
    for name in WF_FILES:
        wf = _wf(name)
        assert ACCOUNT_TOKEN not in str(wf.get("env") or {}), f"{name}: workflow-wide token"
        for jid, job in wf["jobs"].items():
            assert ACCOUNT_TOKEN not in str(job.get("env") or {}), f"{name}:{jid}: job-wide token"
            for s in job.get("steps", []):
                if ACCOUNT_TOKEN not in str(s):
                    continue
                holders += 1
                where = f"{name}:{jid}:{s.get('name')}"
                assert (s.get("env") or {}).get(ACCOUNT_TOKEN) == ref, where
                assert not any(ACCOUNT_TOKEN in str(v) for k, v in s.items() if k != "env"), where
                assert [k for k, v in s["env"].items() if ACCOUNT_TOKEN in str(v)] == [ACCOUNT_TOKEN], where
                mods = re.findall(r"python3? -m ([a-z_.]+)", s.get("run", ""))
                assert mods == ["alpha_bot.ops.budget"], f"{where}: {mods}"
    assert holders, "the minute guard's steps pass the token"


def _stem(name: str) -> str:
    return name.replace("_API_KEY", "").replace("_SECRET_KEY", "")


# Jobs that run several slots one after another, each slot in its own step (2026-11-18, Actions minutes: one billed job
# instead of 9). Their keys are STEP-scoped: nothing job-wide, and each step holds exactly one account's pair.
PER_STEP_KEY_JOBS = {("monitor.yml", "slots"), ("release.yml", "dryrun")}
# ... and they run only the per-slot code each key already ran with as its own matrix job (no external-data parser,
# no budget / dispatch / combined step): every `python -m` module of these jobs is one of these.
PER_STEP_KEY_MODULES = {"alpha_bot.execution.live", "alpha_bot.monitor", "alpha_bot.execution.daylab"}


def test_each_job_holds_at_most_one_accounts_key_pair():
    """Per job (job env + every step env): one account's two secrets at most; each matrix row's pair names one
    account; the keyless gate / self-test / promote jobs get no secret at all. The per-step-key jobs: no secret in
    the job env, each step one account's pair at most, every slot of config/paper_slots.yml exactly once."""
    from alpha_bot.execution.slots import load_slots

    cfg = load_slots()
    for name, jid, job in _jobs():
        refs = _secret_refs(job)
        if (name, jid) in KEYLESS_JOBS:
            assert not refs, f"{name}:{jid} is keyless but references {sorted(refs)}"
            continue
        if (name, jid) in PER_STEP_KEY_JOBS:
            assert not _secret_refs(job.get("env") or {}) and "strategy" not in job, f"{name}:{jid}: job-wide keys"
            pairs = []
            for s in job["steps"]:
                r = _secret_refs(s)
                if not r:
                    continue
                assert len(r) == 2 and len({_stem(x) for x in r}) == 1, f"{name}:{jid}:{s.get('name')} holds {r}"
                assert not any(_secret_refs(v) for k, v in s.items() if k != "env"), s.get("name")   # env only
                slot = s["env"]["SLOT"]
                assert r == {cfg.slot(slot).key_env, cfg.slot(slot).secret_env}, f"{slot} holds {r}"
                pairs.append(slot)
            assert sorted(pairs) == sorted(cfg.slots), f"{name}:{jid}: {pairs}"       # each slot once, own keys
            continue
        if refs == {"matrix.key_env", "matrix.secret_env"}:
            for row in job["strategy"]["matrix"]["include"]:
                assert _stem(row["key_env"]) == _stem(row["secret_env"]), f"{name}:{jid}: {row}"
            continue
        assert len(refs) <= 2 and len({_stem(r) for r in refs}) <= 1, f"{name}:{jid} holds {sorted(refs)}"


@pytest.mark.parametrize("name, jid", sorted(PER_STEP_KEY_JOBS))
def test_per_step_key_jobs_run_only_the_per_slot_code(name, jid):
    """A per-step-key job holds every slot's keys over its run (one step at a time), so it runs nothing else: only the
    engine / monitor / lab modules (plus the release resolver and the push script), no budget, combined or archive."""
    job = _wf(name)["jobs"][jid]
    mods = set()
    for s in job["steps"]:
        mods |= set(re.findall(r"python3? -m ([a-z_.]+)", s.get("run", "")))
        assert "budget" not in s.get("run", "") and "forward_archive" not in s.get("run", ""), s.get("name")
    assert mods and mods <= PER_STEP_KEY_MODULES, sorted(mods - PER_STEP_KEY_MODULES)
    for s in job["steps"]:
        if _secret_refs(s):
            assert 'env "$KEY_ENV=$SLOT_KEY" "$SECRET_ENV=$SLOT_SECRET"' in s["run"] or "daylab monitor" in s["run"]


def test_monitor_combined_job_holds_only_the_slot4_data_key():
    """The budget / combined / external-data archive steps share no job with a trading slot's monitor keys
    (2026-11-18); the exceptions are the G10 options archive (Jeff, 2026-11-18) and the FWD-EVENTS event log
    (2026-11-24): slot4's own pair, data reads only, renamed ALPACA_DATA_*, each in its own one-command step."""
    job = _wf("monitor.yml")["jobs"]["combined"]
    assert not _secret_refs(job.get("env") or {}), "no job-wide keys"
    holders = [s.get("name") for s in job["steps"] if _secret_refs(s)]
    assert len(holders) == 2 and "Options archive" in holders[0] and "Event log" in holders[1], holders
    assert _secret_refs(job) == {"ALPACA_PAPER4_API_KEY", "ALPACA_PAPER4_SECRET_KEY"}
    for name, cmd in (("Options archive", "--sources options"), ("Event log", "alpha_bot.research.event_log run")):
        opt = next(s for s in job["steps"] if name in s.get("name", ""))
        assert set(opt["env"]) == {"ALPACA_DATA_API_KEY", "ALPACA_DATA_SECRET_KEY"}
        assert cmd in opt["run"] and opt["run"].count("python -m") == 1    # the key reaches one command
        assert "echo $ALPACA" not in opt["run"] and "set -x" not in opt["run"]       # never printed
    for s in job["steps"]:                       # the keyless archive step stays keyless
        if "Forward-data archive" in s.get("name", ""):
            assert not s.get("env") and "--sources" not in s["run"]


@pytest.mark.parametrize("name", ["paper-trade.yml", "daylab.yml", "monitor.yml", "optional.yml"])
def test_jobs_with_keys_run_the_resolved_release(name):
    """A job holding broker keys checks out the resolved release sha (release.py), never main HEAD, and runs no
    project code between the first checkout (credentials + resolver fallback) and the second."""
    for jid, job in _wf(name)["jobs"].items():
        if not _secret_refs(job):
            continue
        steps = job["steps"]
        cos = [i for i, s in enumerate(steps) if str(s.get("uses", "")).startswith("actions/checkout")]
        assert len(cos) >= 2, f"{name}:{jid}: expected the two-checkout release pattern"
        assert steps[cos[1]]["with"]["ref"] == "${{ steps.release.outputs.ref }}", f"{name}:{jid}"
        between = " ".join(s.get("run", "") for s in steps[cos[0] + 1:cos[1]])
        assert "pip install" not in between and "python -m" not in between, f"{name}:{jid}: code before checkout"


def test_research_routine_cannot_touch_main_code_or_release_tags():
    text = (REPO / "ops" / "routines" / "research_engineer.md").read_text()
    prompt = text.split("\nPROMPT START\n", 1)[1].split("\nPROMPT END", 1)[0]
    for rule in ("never create, move or delete a tag", "`last-green`", "never `--force`", "never `--no-verify`",
                 "never print, echo, log or commit a", "never push to `main` except",
                 '[ "$(git diff --name-only origin/main inbox)" = "ISSUES.md" ]'):
        assert rule.lower() in prompt.lower(), rule
    assert "never the `workflow` scope" in text
    for p in re.findall(r"git push[^\n`;]*", prompt):
        assert not re.search(r"--force|\s-f\b|--tags|--mirror|--all|\+|\s:|refs/tags|last-green", p), p


def test_broker_errors_never_carry_request_headers():
    """alpaca-py's APIError keeps the HTTP error, whose request holds APCA-API-KEY-ID / -SECRET-KEY: BrokerError's
    text and the 429 backoff read only the response body and Retry-After / X-RateLimit-Reset, never the keys."""
    import requests
    from alpaca.common.exceptions import APIError

    from alpha_bot.config import load_settings
    from alpha_bot.execution.alpaca_broker import AlpacaBroker, _rate_limit_wait
    from alpha_bot.execution.base import BrokerError

    req = requests.Request("GET", "https://paper-api.alpaca.markets/v2/account",
                           headers={"APCA-API-KEY-ID": "KEYVALUE123", "APCA-API-SECRET-KEY": "SECRETVALUE456"}
                           ).prepare()
    resp = requests.Response()
    resp.status_code, resp.request = 429, req
    resp.headers.update({"Retry-After": "2"})
    err = APIError('{"code":42910000,"message":"rate limit exceeded"}', requests.HTTPError(response=resp, request=req))
    assert _rate_limit_wait(err) == 2.0

    class Client:
        def get_account(self):
            raise err

    s = load_settings({"ALPACA_API_KEY": "KEYVALUE123", "ALPACA_SECRET_KEY": "SECRETVALUE456"})
    b = AlpacaBroker(settings=s, client=Client(), retries=1, sleep=lambda _s: None, pace_per_min=None)
    with pytest.raises(BrokerError) as ei:
        b.get_account()
    text = f"{ei.value} {ei.value!r} {ei.value.args}"
    assert "rate limit exceeded" in text
    assert "KEYVALUE123" not in text and "SECRETVALUE456" not in text
