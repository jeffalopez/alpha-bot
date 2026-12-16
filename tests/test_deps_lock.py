"""M3: dependencies are locked (hashes) and every workflow installs through the lock."""
from __future__ import annotations

import hashlib
import re
import subprocess
import tomllib
from pathlib import Path

import pytest
import yaml
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows"
LOCKS = {"requirements.txt": False, "requirements-dev.txt": True}     # file -> includes the [dev] extra
PIN = re.compile(r"^([A-Za-z0-9._-]+)==([^\s;\\]+)\s*(;[^\\]*)?\\?$")
RUNTIME = 'if [ -f scripts/pip_install.sh ]; then bash scripts/pip_install.sh; else pip install -e .; fi'
DEV = 'if [ -f scripts/pip_install.sh ]; then bash scripts/pip_install.sh dev; else pip install -e ".[dev]" -q; fi'


def parse_lock(path: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    cur = None
    for line in path.read_text().splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        m = PIN.match(s)
        if m:
            cur = canonicalize_name(m.group(1))
            assert cur not in out, f"{path.name}: {cur} pinned twice"
            out[cur] = {"version": m.group(2), "marker": (m.group(3) or "").lstrip("; ").strip(), "hashes": set()}
        elif s.startswith("--hash=sha256:"):
            assert cur, f"{path.name}: hash before any pin"
            h = s.removeprefix("--hash=sha256:").rstrip(" \\")
            assert re.fullmatch(r"[0-9a-f]{64}", h), s
            out[cur]["hashes"].add(h)
        else:
            raise AssertionError(f"{path.name}: unexpected line {s!r} (only pins and hashes; no -e, no URLs)")
    return out


def pyproject() -> dict:
    return tomllib.loads((ROOT / "pyproject.toml").read_text())


@pytest.mark.parametrize("name", sorted(LOCKS))
def test_every_pin_is_exact_and_hashed(name):
    lock = parse_lock(ROOT / name)
    assert lock
    for pkg, p in lock.items():
        assert p["hashes"], f"{name}: {pkg} has no --hash (pip --require-hashes would refuse the file)"


@pytest.mark.parametrize("name", sorted(LOCKS))
def test_lock_is_fresh_for_this_pyproject(name):
    head = (ROOT / name).read_text().splitlines()[:3]
    want = hashlib.sha256((ROOT / "pyproject.toml").read_bytes()).hexdigest()
    assert f"# pyproject-sha256: {want}" in head, (
        f"pyproject.toml changed since {name} was generated: run scripts/lock_deps.sh (README 'Dependency updates')")


@pytest.mark.parametrize("name, dev", sorted(LOCKS.items()))
def test_lock_satisfies_every_pyproject_requirement(name, dev):
    lock = parse_lock(ROOT / name)
    p = pyproject()["project"]
    reqs = list(p["dependencies"]) + (list(p["optional-dependencies"]["dev"]) if dev else [])
    for r in map(Requirement, reqs):
        n = canonicalize_name(r.name)
        assert n in lock, f"{name}: {n} missing"
        assert r.specifier.contains(lock[n]["version"], prereleases=True), (name, n, lock[n]["version"])


def test_runtime_and_dev_locks_pin_the_same_versions():
    # release.yml's pytest installs the dev lock, its dry runs and every trading job the runtime one: a shared
    # package at two versions would mean trading runs something the tests never saw
    run, dev = parse_lock(ROOT / "requirements.txt"), parse_lock(ROOT / "requirements-dev.txt")
    assert set(run) <= set(dev)
    for pkg in run:
        assert run[pkg]["version"] == dev[pkg]["version"] and run[pkg]["hashes"] == dev[pkg]["hashes"], pkg
    assert {"pytest", "ruff", "hypothesis"} <= set(dev) - set(run)


def test_lock_covers_linux_py312():
    # no package is excluded from Linux by a marker that would leave a runtime dependency uninstalled there
    for pkg, p in parse_lock(ROOT / "requirements.txt").items():
        assert "linux" not in p["marker"] and "python_version <" not in p["marker"], (pkg, p["marker"])


def _install_steps():
    for p in sorted(WF.glob("*.yml")):
        for jid, job in yaml.safe_load(p.read_text())["jobs"].items():
            for s in job.get("steps", []):
                if "pip install" in s.get("run", "") or "pip_install" in s.get("run", ""):
                    yield p.name, jid, s


def test_every_workflow_install_goes_through_the_lock():
    seen = 0
    for name, jid, s in _install_steps():
        lines = [ln for ln in s["run"].splitlines() if "pip install" in ln or "pip_install" in ln]
        assert len(lines) == 1, (name, jid)
        line = lines[0].split("   #")[0].strip()
        if name == "research-run.yml":           # installs the research branch's checkout, from ./work
            assert line == RUNTIME.replace("scripts/", "work/scripts/").replace("-e .;", "-e ./work -q;"), line
        else:
            assert line in (RUNTIME, DEV), (name, jid, line)
        seen += 1
    assert seen >= 15                            # 2026-11-18: monitor.yml + release.yml per-slot jobs merged


def test_tests_and_self_tests_install_the_dev_lock_trading_the_runtime_lock():
    dev_jobs = {(n, j) for n, j, s in _install_steps() if "pip_install.sh dev" in s["run"]}
    assert dev_jobs == {("release.yml", "workflows"), ("release.yml", "tests"), ("monitor.yml", "selftest"),
                        ("optional.yml", "thorough"), ("branch-check.yml", "check")}


def test_pip_cache_key_follows_the_lock():
    # setup-python's pip cache key hashes **/requirements.txt by default: keep that default (no
    # cache-dependency-path) so a rollback restores the older lock's cache; --require-hashes re-verifies
    # every cached wheel anyway
    for p in sorted(WF.glob("*.yml")):
        for jid, job in yaml.safe_load(p.read_text())["jobs"].items():
            for s in job.get("steps", []):
                if "setup-python" in s.get("uses", "") and (s.get("with") or {}).get("cache") == "pip":
                    if p.name != "research-run.yml":
                        assert "cache-dependency-path" not in s["with"], (p.name, jid)


def test_install_script_uses_hash_checking_and_no_deps(tmp_path):
    sh = (ROOT / "scripts" / "pip_install.sh").read_text()
    assert "--require-hashes" in sh and "--only-binary=:all:" in sh and "--no-deps -e ." in sh and " check" in sh
    # the script's real control flow, with a fake pip that records its calls
    log = tmp_path / "calls"
    fake = tmp_path / "pip"
    fake.write_text(f'#!/usr/bin/env bash\necho "$*" >> {log}\n')
    fake.chmod(0o755)
    for arg, lock in (("", "requirements.txt"), ("dev", "requirements-dev.txt")):
        log.write_text("")
        subprocess.run(["bash", str(ROOT / "scripts" / "pip_install.sh"), *([arg] if arg else [])], check=True,
                       env={"PIP": str(fake), "PATH": "/usr/bin:/bin"}, capture_output=True)
        calls = log.read_text().splitlines()
        assert calls[0].startswith("install") and f"-r {lock}" in calls[0] and "--require-hashes" in calls[0]
        assert "--no-deps -e ." in calls[1] and calls[2] == "check"


def test_lock_script_keeps_both_locks_consistent():
    sh = (ROOT / "scripts" / "lock_deps.sh").read_text()
    assert "--generate-hashes" in sh and "--universal" in sh and "--python-version 3.12" in sh
    assert '-c "$tmp/requirements-dev.txt"' in sh and "pyproject-sha256" in sh


def test_xdist_is_dev_only_and_the_suite_uses_it_only_when_installed():
    """2026-11-18: pytest-xdist runs release verification and the self-test on every runner core. It is in the dev lock
    only (never what trading installs), and the workflows pass `-n auto` only when the checked-out release has it:
    a release from before the lock would otherwise exit "unrecognized arguments" = an unknown self-test failure."""
    assert "pytest-xdist" in parse_lock(ROOT / "requirements-dev.txt")
    assert "pytest-xdist" not in parse_lock(ROOT / "requirements.txt")
    guard = 'N=""; if python -c "import xdist" 2>/dev/null; then N="-n auto"; fi'
    rel = next(s for s in yaml.safe_load((WF / "release.yml").read_text())["jobs"]["tests"]["steps"]
               if s.get("name") == "Full test suite")
    assert guard in rel["run"] and "pytest -q $N" in rel["run"]
    st = next(s for s in yaml.safe_load((WF / "monitor.yml").read_text())["jobs"]["selftest"]["steps"]
              if s.get("name") == "Offline tests")
    assert guard in st["run"] and st["run"].index(guard) < st["run"].index("pytest -q $N >")
