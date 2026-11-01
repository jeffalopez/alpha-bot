"""Shared pytest config. Hypothesis profiles for the property suite (tests/property/):

- "ci" (default): 50 examples per property, fast enough for every `pytest -q`.
- "thorough": thousands of examples. Run before merging engine/risk changes:
  `HYPOTHESIS_PROFILE=thorough pytest -q tests/property`.
"""
from __future__ import annotations

import os

from hypothesis import HealthCheck, settings

_COMMON = dict(deadline=None, print_blob=True,
               suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large, HealthCheck.filter_too_much])
settings.register_profile("ci", max_examples=50, **_COMMON)
settings.register_profile("thorough", max_examples=3000, **_COMMON)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))

# Excess-of-T-bill Sharpe: never download recent T-bill rates during tests (data/riskfree.py).
os.environ.setdefault("ALPHA_BOT_RF_OFFLINE", "1")
