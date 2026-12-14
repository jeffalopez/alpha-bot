"""Account-wide minutes (2026-12-14): every private repo shares the 2,000, so the guard counts the other repos too,
and caps the tier at AMBER when it can't see them. Offline."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from alpha_bot.ops import budget as B

NOW = datetime(2026, 12, 14, 21, 0, tzinfo=UTC)


def _job(name, start, secs):
    st = datetime.fromisoformat(start).replace(tzinfo=UTC)
    return {"name": name, "status": "completed", "conclusion": "success", "labels": ["ubuntu-latest"],
            "started_at": st.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "completed_at": (st + timedelta(seconds=secs)).strftime("%Y-%m-%dT%H:%M:%SZ"), "steps": []}


def _run(rid, wf, created):
    return {"id": rid, "name": wf, "event": "push", "created_at": created, "run_attempt": 1, "status": "completed"}


class Account:
    """Serves /user/repos and each repo's runs/jobs. ``broken`` repos answer with an error."""

    def __init__(self, repos: dict[str, list[tuple[dict, list[dict]]]], broken=(), list_fails=False):
        self.repos, self.broken, self.list_fails, self.calls = repos, set(broken), list_fails, []

    def __call__(self, path, params):
        self.calls.append(path)
        if path == "/user/repos":
            if self.list_fails:
                raise RuntimeError("401")
            return [{"full_name": r} for r in self.repos] if params["page"] == 1 else []
        repo = path.split("/repos/")[1].split("/actions")[0]
        if repo in self.broken:
            raise RuntimeError("403")
        if path.endswith("/actions/runs"):
            return {"workflow_runs": [r for r, _ in self.repos[repo]] if params["page"] == 1 else []}
        rid = int(path.split("/runs/")[1].split("/")[0])
        return {"jobs": next(j for r, j in self.repos[repo] if r["id"] == rid)}


SCREEPS = [(_run(1, "Test gate", "2026-12-11T10:00:00Z"), [_job("gate", "2026-12-11T10:00:10", 17 * 60 - 5)]),
           (_run(2, "Deploy to Screeps", "2026-12-12T10:00:00Z"), [_job("deploy", "2026-12-12T10:00:10", 1430)])]


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.delenv(B.ACCOUNT_REPOS_ENV, raising=False)
    monkeypatch.delenv(B.ACCOUNT_TOKEN_ENV, raising=False)


def test_other_repos_count_toward_used_and_projection():
    acct = Account({"jeffalopez/alpha-bot": [], "jeffalopez/screeps-womper": SCREEPS})
    cache = B.refresh_others(B.empty_cache("2026-12"), NOW, "jeffalopez/alpha-bot", token="t", getter=acct)
    assert cache["others"]["status"] == "ok"
    assert not any("/repos/jeffalopez/alpha-bot/" in c for c in acct.calls)       # its own runs are counted elsewhere
    s = B.summarize(cache, {}, NOW)
    assert s["used_own"] == 0 and s["used_other_repos"] == 17 + 24 and s["used"] == 41
    assert s["other_repos"]["by_repo"] == {"jeffalopez/screeps-womper": 41}
    assert s["other_repos"]["projected_more"] > 0
    assert s["projected"]["full"] >= 41 + s["other_repos"]["projected_more"]


def test_the_shared_cap_turns_the_guard_red():
    big = [(_run(i, "Test gate", "2026-12-11T10:00:00Z"), [_job("gate", "2026-12-11T10:00:10", 60 * 60 - 5)])
           for i in range(1, 33)]                                           # 32 x 60 = 1,920 min elsewhere
    acct = Account({"jeffalopez/screeps-womper": big})
    cache = B.refresh_others(B.empty_cache("2026-12"), NOW, "jeffalopez/alpha-bot", token="t", getter=acct)
    s = B.summarize(cache, {}, NOW)
    assert s["used"] == 1920 and s["tier"] == B.RED


def test_no_token_is_blind_and_caps_the_tier_at_amber():
    cache = B.refresh_others(B.empty_cache("2026-12"), NOW, "jeffalopez/alpha-bot")
    assert cache["others"]["status"] == "blind" and B.ACCOUNT_TOKEN_ENV in cache["others"]["reason"]
    s = B.summarize(cache, {}, NOW)
    assert s["tier"] == B.AMBER and s["tier_reason"].startswith("blind")
    assert any(B.ACCOUNT_TOKEN_ENV in w for w in s["warnings"])


def test_an_unreadable_repo_is_blind_but_keeps_its_last_count():
    acct = Account({"jeffalopez/screeps-womper": SCREEPS})
    cache = B.refresh_others(B.empty_cache("2026-12"), NOW, "jeffalopez/alpha-bot", token="t", getter=acct)
    acct.broken.add("jeffalopez/screeps-womper")
    cache = B.refresh_others(cache, NOW + timedelta(hours=1), "jeffalopez/alpha-bot", token="t", getter=acct)
    assert cache["others"]["status"] == "blind"
    assert B.summarize(cache, {}, NOW + timedelta(hours=1))["used_other_repos"] == 41


def test_a_failed_repo_listing_is_blind():
    acct = Account({}, list_fails=True)
    cache = B.refresh_others(B.empty_cache("2026-12"), NOW, "jeffalopez/alpha-bot", token="t", getter=acct)
    assert cache["others"]["status"] == "blind" and "list" in cache["others"]["reason"]


def test_explicit_repo_list_and_none(monkeypatch):
    acct = Account({"jeffalopez/screeps-womper": SCREEPS, "jeffalopez/brix-app": []})
    monkeypatch.setenv(B.ACCOUNT_REPOS_ENV, "jeffalopez/screeps-womper")
    cache = B.refresh_others(B.empty_cache("2026-12"), NOW, "jeffalopez/alpha-bot", token="t", getter=acct)
    assert "/user/repos" not in acct.calls and list(cache["others"]["repos"]) == ["jeffalopez/screeps-womper"]
    monkeypatch.setenv(B.ACCOUNT_REPOS_ENV, "none")
    cache = B.refresh_others(B.empty_cache("2026-12"), NOW, "jeffalopez/alpha-bot")
    assert cache["others"]["status"] == "ok" and cache["others"]["repos"] == {}


def test_last_months_other_repos_are_dropped():
    acct = Account({"jeffalopez/screeps-womper": SCREEPS})
    cache = B.refresh_others(B.empty_cache("2026-12"), NOW, "jeffalopez/alpha-bot", token="t", getter=acct)
    jan = datetime(2027, 1, 2, 12, 0, tzinfo=UTC)
    acct.repos["jeffalopez/screeps-womper"] = []
    cache = B.refresh_others(B.roll_month(cache, jan), jan, "jeffalopez/alpha-bot", token="t", getter=acct)
    assert B.summarize(cache, {}, jan)["used_other_repos"] == 0


def test_old_caches_without_others_keep_their_behaviour():
    s = B.summarize(B.empty_cache("2026-12"), {}, NOW)
    assert s["used_other_repos"] == 0 and s["other_repos"]["status"] == "not checked"
