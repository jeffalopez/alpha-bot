"""The virtual runner's VIX input: FRED VIXCLS, else the same close from Cboe (2026-12-20: FRED answered 403)."""
from datetime import date

import pandas as pd
import pytest
import requests

from alpha_bot.data import longhist
from alpha_bot.execution import virtual as V


class Resp:
    def __init__(self, text, status=200):
        self.text, self.status_code = text, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")


def cboe_csv(n=9000, last=17.39):
    days = pd.bdate_range(end="2026-12-18", periods=n)
    rows = [f"{d:%m/%d/%Y},1,2,0.5,{20.0 if i < n - 1 else last:.6f}" for i, d in enumerate(days)]
    return "DATE,OPEN,HIGH,LOW,CLOSE\n" + "\n".join(rows) + "\n"


def test_cboe_history_parses_to_the_close_by_date():
    s = V.cboe_vix_close(Resp(cboe_csv()))
    assert s.index[-1] == pd.Timestamp("2026-12-18") and s.iloc[-1] == pytest.approx(17.39) and s.name == "VIXCLS"


@pytest.mark.parametrize("bad", [Resp("<html>Access Denied</html>", 403), Resp(cboe_csv(n=40)),
                                 Resp(cboe_csv(last=0.0))])
def test_a_wrong_looking_cboe_file_is_refused(bad):
    with pytest.raises((requests.HTTPError, ValueError, KeyError)):
        V.cboe_vix_close(bad)


def test_fred_down_uses_cboe_and_fred_up_never_asks_cboe(monkeypatch):
    asked = []

    class Session:
        def get(self, url, **kw):
            asked.append(url)
            return Resp(cboe_csv())

    def boom(self, series):
        raise requests.HTTPError("403 Client Error: Forbidden")
    monkeypatch.setattr(longhist.Downloader, "__init__",
                        lambda self, **kw: setattr(self, "session", Session()) or None)
    monkeypatch.setattr(longhist.Downloader, "fred", boom)
    df = V.fred_vix("VIX", date(2026, 12, 1), date(2026, 12, 17))
    assert asked == [V.CBOE_VIX_URL]
    assert df.index[0] == pd.Timestamp("2026-12-01") and df.index[-1] == pd.Timestamp("2026-12-17")   # clipped to end
    asked.clear()
    ok = pd.Series([20.0, 21.0], index=pd.to_datetime(["2026-12-16", "2026-12-17"]), name="VIXCLS")
    monkeypatch.setattr(longhist.Downloader, "fred", lambda self, series: ok)
    assert V.fred_vix("VIX", date(2026, 12, 1), date(2026, 12, 17))["close"].tolist() == [20.0, 21.0] and asked == []


# ---------------------------------------------------------------- longhist.Downloader.fred: keyed API first
def test_fred_tries_the_keyed_api_first_then_the_keyless_csv(monkeypatch):
    from alpha_bot.data import riskfree

    monkeypatch.delenv(longhist.KEYLESS_ONLY_ENV, raising=False)
    api = pd.Series([20.0], index=pd.to_datetime(["2026-12-18"]), name="VIXCLS")
    calls = []
    monkeypatch.setattr(riskfree, "fetch_fred_api", lambda series, session=None: calls.append(series) or api)
    dl = longhist.Downloader(pause=0.0, retries=0)
    monkeypatch.setattr(dl, "_get", lambda *a, **k: pytest.fail("the CSV must not be asked when the API answers"))
    assert dl.fred("VIXCLS").tolist() == [20.0] and calls == ["VIXCLS"]

    def no_key(series, session=None):
        raise RuntimeError("FRED_API_KEY is not set")
    monkeypatch.setattr(riskfree, "fetch_fred_api", no_key)
    monkeypatch.setattr(dl, "_get", lambda url, params: Resp("DATE,VIXCLS\n2026-12-17,21.0\n2026-12-18,.\n"))
    s = dl.fred("VIXCLS")
    assert s.tolist() == [21.0] and s.name == "VIXCLS"


def test_an_injected_session_or_the_keyless_switch_never_uses_the_keyed_api(monkeypatch):
    from alpha_bot.data import riskfree

    monkeypatch.setattr(riskfree, "fetch_fred_api", lambda *a, **k: pytest.fail("keyed API used"))

    class Session:
        def get(self, url, params=None, headers=None, timeout=None):
            return Resp("DATE,X\n2026-12-18,1.5\n")
    assert longhist.Downloader(session=Session(), pause=0.0).fred("X").tolist() == [1.5]
    monkeypatch.setenv(longhist.KEYLESS_ONLY_ENV, "1")
    dl = longhist.Downloader(pause=0.0, retries=0)
    monkeypatch.setattr(dl, "_get", lambda url, params: Resp("DATE,X\n2026-12-18,2.5\n"))
    assert dl.fred("X").tolist() == [2.5]
