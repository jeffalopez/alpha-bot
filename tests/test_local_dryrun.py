"""scripts/local_dryrun.py: the Mac practice run mirrors the workflows, isolates keys, propagates failures."""
from __future__ import annotations

import importlib.util
import shlex
import sys
from pathlib import Path

import pytest
import yaml

from alpha_bot.execution.slots import load_slots
from alpha_bot.ops import fallback

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows"


def _load():
    spec = importlib.util.spec_from_file_location("local_dryrun", ROOT / "scripts" / "local_dryrun.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["local_dryrun"] = mod
    spec.loader.exec_module(mod)
    return mod


LD = _load()
CFG = load_slots(ROOT / "config" / "paper_slots.yml")
ALL_KEYS = sorted({k for s in CFG.slots.values() for k in (s.key_env, s.secret_env)})


def _paths(tmp: Path, code: Path | None = None, python: str = "python") -> fallback.Paths:
    return fallback.Paths(home=tmp, python=Path(python), log_file=tmp / "log", env_file=tmp / ".env",
                          code_dir=code or Path("$GITHUB_WORKSPACE"))


def _full_env() -> dict[str, str]:
    env = {k: f"value-of-{k}" for k in ALL_KEYS}
    env.update(FRED_API_KEY="fred", LIVE_TRADING_APPROVED="yes", TRADING_MODE="live", GITHUB_RUN_ID="123")
    return env


# ====================================================================== env isolation
def test_child_env_holds_only_its_own_slot_keys(tmp_path):
    paths = _paths(tmp_path)
    jobs = LD.build_jobs(CFG, paths, Path("$OUT"))
    keyed = [j for j in jobs if j.keys]
    assert {j.slot for j in keyed if j.slot} == set(CFG.slots)
    for j in jobs:
        env = LD.child_env(paths, _full_env(), j)
        alpaca = sorted(k for k in env if k.startswith("ALPACA_"))
        assert alpaca == sorted(j.keys or ()), j.name
        if j.slot:
            s = CFG.slot(j.slot)
            assert set(alpaca) == {s.key_env, s.secret_env}
        assert env["TRADING_MODE"] == "paper"
        assert env["GITHUB_ACTIONS"] == "true" and env["CI"] == "true"
        assert "GITHUB_RUN_ID" not in env and "LIVE_TRADING_APPROVED" not in env and "FRED_API_KEY" not in env
        assert env["HOME"] == str(paths.envhome)
    j = next(j for j in jobs if j.name == "paper slot2")
    assert LD.child_env(paths, _full_env(), j, run_id="9")["GITHUB_RUN_ID"] == "9"


PROBE = '''
import os, sys, dotenv
dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
dotenv.load_dotenv(sys.argv[1])
dotenv.load_dotenv()
from alpha_bot.config import load_dotenv as cfg_load   # the engines' own import path
cfg_load(sys.argv[1])
print("KEYS=" + ",".join(sorted(k for k in os.environ if k.startswith("ALPACA_"))))
print("HOME=" + os.environ["HOME"])
'''


def test_child_process_sees_only_its_keys_and_no_dotenv(tmp_path):
    """Real subprocess through the shim: .env files next to the code, in cwd and at ~/alpha-bot all ignored."""
    code = tmp_path / "code"
    (code / "src").mkdir(parents=True)
    (code / "src" / "ld_probe.py").write_text(PROBE)
    (code / "src" / "alpha_bot").symlink_to(ROOT / "src" / "alpha_bot")
    dotenv_text = "\n".join(f"{k}=leak" for k in ALL_KEYS) + "\n"
    for d in (code, code / "src", tmp_path):
        (d / ".env").write_text(dotenv_text)
    paths = _paths(tmp_path / "scratch", code=code, python=sys.executable)
    paths.envhome.mkdir(parents=True)
    job = LD.Job("paper slot3", "paper", "slot3", ("ALPACA_PAPER3_API_KEY", "ALPACA_PAPER3_SECRET_KEY"),
                 [[sys.executable, "-m", "ld_probe", str(code / ".env"), "--dry-run"]], code / "src", 1, 60)
    LD.run_job(job, _full_env(), paths, tmp_path / "logs")
    out = job.log.read_text()
    assert job.rc == 0, out
    assert "KEYS=ALPACA_PAPER3_API_KEY,ALPACA_PAPER3_SECRET_KEY\n" in out
    assert f"HOME={paths.envhome}" in out
    assert "value-of" not in out and "leak" not in out


def test_never_execute():
    for j in LD.build_jobs(CFG, _paths(Path("/x")), Path("$OUT")):
        for argv in j.steps:
            assert "--execute" not in argv
    bad = LD.Job("paper slot1", "paper", "slot1", None, [["py", "-m", "alpha_bot.execution.live", "--execute"]],
                 Path("/x"), 1, 1)
    with pytest.raises(RuntimeError):
        LD._check_safe_all(bad)
    nomode = LD.Job("virtual", "virtual", None, None, [["py", "-m", "alpha_bot.execution.virtual", "--all"]],
                    Path("/x"), 1, 1)
    with pytest.raises(RuntimeError):
        LD._check_safe_all(nomode)


# ====================================================================== parity with the workflow YAML
def _wf(name: str) -> dict:
    return yaml.safe_load((WF / name).read_text())


def _cmd(run: str, module: str) -> list[str]:
    """The `python -m <module>` command of a step's run script, tokenized, `env K=V` prefix dropped."""
    text = run.replace("\\\n", " ")
    for line in text.splitlines():
        if f"python -m {module}" in line:
            toks = shlex.split(line, comments=True)
            toks = toks[toks.index("python"):]
            if ">" in toks:
                toks = toks[:toks.index(">")]
            return [t for t in toks if t != "2>&1"]
    raise AssertionError(f"{module} not in {run!r}")


def _step(job: dict, contains: str) -> str:
    return next(s["run"] for s in job["steps"] if contains in s.get("run", ""))


def _subst(toks: list[str], **v: str) -> list[str]:
    out = []
    for t in toks:
        # "$@": paper-trade.yml's `set -- --phase "$PHASE"` (auto = the engine default; postopen only at 14:45 UTC,
        # which the practice run doesn't model)
        if t in ("$ARGS", "$@") or "TESTS_FAILED" in t:
            continue
        for k, val in v.items():
            t = t.replace(f"${k}", val)
        out.append(t)
    return out


def _ours(argv: list[str]) -> list[str]:
    return ["python", *argv[1:]]


def test_trading_matrix_equals_paper_trade_and_monitor_yml():
    paths = _paths(Path("/x"))
    jobs = LD.build_jobs(CFG, paths, Path("$OUT"))
    ours = {(j.slot, j.keys) for j in jobs if j.kind == "paper"}
    inc = _wf("paper-trade.yml")["jobs"]["paper"]["strategy"]["matrix"]["include"]
    assert {(m["slot"], (m["key_env"], m["secret_env"])) for m in inc} == ours
    # monitor.yml (2026-11-18): one step per slot in the `slots` job, each with its own keys in the step env
    mon = [s["env"] for s in _wf("monitor.yml")["jobs"]["slots"]["steps"] if "SLOT_KEY" in (s.get("env") or {})]
    assert {(e["SLOT"], (e["KEY_ENV"], e["SECRET_ENV"])) for e in mon} == ours
    assert {j.slot for j in jobs if j.kind == "monitor"} == {s for s, _ in ours}
    assert {j.slot for j in jobs if j.kind == "daylab"} == set(CFG.lab_slots())


def test_paper_and_virtual_commands_match_paper_trade_yml():
    wf = _wf("paper-trade.yml")["jobs"]
    paper = _cmd(_step(wf["paper"], "alpha_bot.execution.live"), "alpha_bot.execution.live")
    # "$@" = `--phase auto` on the pre-open triggers (= live.py's CLI default; empty on a release from before the
    # post-open leg) and `--phase postopen` only on the 14:45 cron: the practice run's argv without it is the same
    assert paper.count("$@") == 1
    paper = [t for t in paper if t != "$@"]
    virtual = _cmd(_step(wf["virtual"], "alpha_bot.execution.virtual"), "alpha_bot.execution.virtual")
    jobs = {j.name: j for j in LD.build_jobs(CFG, _paths(Path("/x")), Path("$OUT"))}
    for s in CFG.trading_slots():
        assert _ours(jobs[f"paper {s}"].steps[0]) == _subst(paper, SLOT=s, MODE="--dry-run")
    assert _ours(jobs["virtual"].steps[0]) == virtual + ["--dry-run"]     # Actions writes; practice doesn't


def test_daylab_commands_match_daylab_yml():
    wf = _wf("daylab.yml")
    jobs = {j.name: j for j in LD.build_jobs(CFG, _paths(Path("/x")), Path("$OUT"), phase="repair")}
    seen = set()
    for jid, job in wf["jobs"].items():
        if jid == "gate":                       # the keyless pre-check job (ops/precheck.py) runs no lab code
            continue
        slot = (job.get("env") or {}).get("SLOT") or wf["env"]["SLOT"]
        toks = _cmd(_step(job, "alpha_bot.execution.daylab run"), "alpha_bot.execution.daylab")
        assert _ours(jobs[f"daylab {slot}"].steps[0]) == _subst(toks, SLOT=slot, MODE="--dry-run", PHASE="repair")
        seen.add(slot)
    assert seen == set(CFG.lab_slots())


def test_monitor_commands_match_monitor_yml():
    wf = _wf("monitor.yml")["jobs"]
    # every slot step runs the same script (tests/test_slots.py); its own temp dir T = $RUNNER_TEMP/<slot>, its own
    # paper-reports worktree W (= the practice run's scratch root), CACHE = data/cache/live unless a stock slot's own
    selftest = _cmd(_step(wf["slots"], "alpha_bot.execution.live"), "alpha_bot.execution.live")
    monitor = _cmd(_step(wf["slots"], "alpha_bot.monitor --root"), "alpha_bot.monitor")
    rt = "$RUNNER_TEMP"
    for s in CFG.trading_slots():
        dry, mon = LD.monitor_commands("python", s, Path("$OUT"), Path(f"{rt}/{s}/st"), Path(f"{rt}/{s}/rep"),
                                       Path(f"{rt}/{s}/dryrun.log"), dryrun_rc="$DRYRUN_RC")
        assert dry == _subst(selftest, SLOT=s, T=f"{rt}/{s}", CACHE="data/cache/live")
        # $ARGS = "--dryrun-rc $DRYRUN_RC --dryrun-log $T/dryrun.log" (no --tests-rc: no pytest job)
        assert mon == _subst(monitor, SLOT=s, WEEKLY="auto", W="$OUT", CACHE="data/cache/live") + [
            "--dryrun-rc", "$DRYRUN_RC", "--dryrun-log", f"{rt}/{s}/dryrun.log", "--dry-run"]
    jobs = {j.name: j for j in LD.build_jobs(CFG, _paths(Path("/x")), Path("$OUT"))}
    for s in CFG.trading_slots():               # build_jobs wires monitor_commands with the per-slot temp dir
        j = jobs[f"monitor {s}"]
        tmp = Path("/x") / "run" / s / "monitor-tmp"
        assert j.steps == list(LD.monitor_commands("python", s, Path("$OUT"), tmp / "st", tmp / "rep",
                                                   tmp / "dryrun.log"))
        assert j.copy_state[1] == tmp / "st"
    labs = [s for s in wf["slots"]["steps"] if "alpha_bot.execution.daylab monitor" in s.get("run", "")]
    assert [s["env"]["SLOT"] for s in labs] == list(CFG.lab_slots())
    for step in labs:
        slot = step["env"]["SLOT"]
        lab = _cmd(step["run"], "alpha_bot.execution.daylab")
        assert _ours(jobs[f"monitor {slot}"].steps[0]) == _subst(lab, SLOT=slot, WEEKLY="auto", W="$OUT")
    combined = _cmd(_step(wf["combined"], "alpha_bot.monitor.combined"), "alpha_bot.monitor.combined")
    assert _ours(jobs["combined"].steps[0]) == _subst(combined, WEEKLY="auto") + ["--dry-run"]


def test_shim_roundtrip_and_now_flag():
    argv = ["py", "-m", "alpha_bot.execution.live", "--dry-run"]
    assert LD.unshim(LD.shim_argv(argv)) == argv
    jobs = LD.build_jobs(CFG, _paths(Path("/x")), Path("$OUT"), now_arg="2026-11-02T08:50", kinds=("paper",),
                         slots=["slot1"])
    assert [j.name for j in jobs] == ["paper slot1"]
    assert jobs[0].steps[0][-2:] == ["--now", "2026-11-02T08:50"]


# ====================================================================== failure propagation
def test_failure_propagates_to_exit_code(tmp_path, monkeypatch, capsys):
    calls = []

    def runner(argv, env, cwd, timeout, out):
        argv = LD.unshim(argv)
        calls.append((argv, sorted(k for k in env if k.startswith("ALPACA_"))))
        slot = argv[argv.index("--slot") + 1] if "--slot" in argv else None
        rc = 1 if slot == "slot3" and "alpha_bot.execution.live" in argv else 0
        if out:
            Path(out).parent.mkdir(parents=True, exist_ok=True)
            Path(out).write_text(f"[live] {slot} x dry-run status={'error' if rc else 'ok'} fill=d orders=2 in 1s\n")
        return rc

    envf = tmp_path / ".env"
    envf.write_text("\n".join(f"{k}=v" for k in ALL_KEYS if "PAPER5" not in k) + "\n")
    monkeypatch.setattr(LD, "checkout_code", lambda ref, scratch, fetch: (ROOT, "test"))
    monkeypatch.setattr(LD, "stage_state", lambda out, fetch: "none")
    monkeypatch.setattr(LD, "seed_caches", lambda jobs, seed: None)
    monkeypatch.setattr(fallback, "subprocess_runner", runner)
    for k in ALL_KEYS:
        monkeypatch.delenv(k, raising=False)
    rc = LD.main(["--scratch", str(tmp_path / "s"), "--env-file", str(envf), "--jobs", "paper,monitor",
                  "--seed-cache", str(tmp_path)])
    text = capsys.readouterr().out
    assert rc == 1
    assert "FAILED paper slot3" in text and "FAILED monitor slot3" not in text   # self-test rc is a note only
    row5 = next(ln for ln in text.splitlines() if ln.startswith("paper slot5"))
    assert " skip " in row5                                                     # no keys: skipped, not failed
    row1 = next(ln for ln in text.splitlines() if ln.startswith("paper slot1"))
    assert " ok " in row1 and " 2 " in row1
    for argv, keys in calls:
        slot = argv[argv.index("--slot") + 1] if "--slot" in argv else None
        if slot:
            s = CFG.slot(slot)
            assert keys == sorted([s.key_env, s.secret_env])


def test_all_ok_exits_zero(tmp_path):
    jobs = [LD.Job(f"paper s{i}", "paper", None, None, [["py", "-m", "m", "--dry-run"]], tmp_path, 1, 1)
            for i in range(3)]
    LD.run_all(jobs, {}, _paths(tmp_path), tmp_path / "logs", runner=lambda *a: 0, echo=lambda *_: None)
    assert LD.failed(jobs) == [] and all(j.status == "ok" for j in jobs)
    jobs[1].rc = 2
    assert LD.failed(jobs) == [jobs[1]]
    assert "paper s0" in LD.table(jobs)


def test_strict_and_setup_errors(tmp_path):
    def runner(argv, env, cwd, timeout, out):
        Path(out).write_text("[live] slot1 x dry-run status=aborted fill=d orders=0 in 1s\n")
        return 0

    ok = LD.Job("paper slot1", "paper", "slot1", None, [["py", "-m", "alpha_bot.execution.live", "--dry-run"]],
                tmp_path, 1, 1)
    bad = LD.Job("paper slot2", "paper", "slot2", None, [["py", "-m", "alpha_bot.execution.live", "--execute"]],
                 tmp_path, 1, 1)
    LD.run_all([ok, bad], {}, _paths(tmp_path), tmp_path / "logs", runner=runner, echo=lambda *_: None)
    assert ok.status == "aborted" and LD.failed([ok]) == [] and LD.failed([ok], strict=True) == [ok]
    assert bad.status == "FAIL" and bad.rc == 2 and "refusing" in bad.note and LD.failed([ok, bad]) == [bad]
