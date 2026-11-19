import pandas as pd

from alpha_bot.data import share_counts as SC


def test_cap_checks():
    assert SC.plausible(1e11) and not SC.plausible(5e12) and not SC.plausible(1e7)
    assert not SC.plausible(float("nan"))
    assert SC.turnover_implausible(3.7e8, 1e9)                  # trades > 50% of its cap a day
    assert SC.turnover_implausible(3.87e12, 5.6e7)              # VSLR 2020-08: 1,000x share-count error
    assert not SC.turnover_implausible(5e11, 1e9)
    assert not SC.turnover_implausible(5e11, float("nan"))      # no volume: no verdict
    assert SC.cap_problem(5e12) == "implausible"
    assert SC.cap_problem(3.7e8, 1e9) == "turnover_implausible"
    assert SC.cap_problem(5e11, 1e9) is None


def test_foreign_filer_uses_latest_filing_known_at_d():
    forms = pd.DataFrame({"filed": pd.to_datetime(["2018-03-01", "2019-04-01"]), "form": ["10-K", "20-F"]})
    assert not SC.foreign_filer(forms, pd.Timestamp("2019-01-31"))
    assert SC.foreign_filer(forms, pd.Timestamp("2019-04-30"))
    assert not SC.foreign_filer(forms, pd.Timestamp("2019-04-01"))   # filed that day: known only the next day
    assert not SC.foreign_filer(None, pd.Timestamp("2019-04-30"))


def test_tmb_script_uses_the_shared_checks():
    import importlib.util
    from pathlib import Path
    p = Path(__file__).resolve().parents[1] / "scripts" / "tmb_investable.py"
    spec = importlib.util.spec_from_file_location("tmb_investable_sc", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.plausible is SC.plausible and m.turnover_implausible is SC.turnover_implausible
    assert m.foreign_filer is SC.foreign_filer
