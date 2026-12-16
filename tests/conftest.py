"""Shared Pytest fixtures using a small deterministic test DataFrame (no fabricated benchmark claims)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def sample_iomt_df() -> pd.DataFrame:
    """Create a small structured DataFrame mimicking IoMT network flow + biometric columns."""
    rng = np.random.default_rng(42)
    n = 180
    normal_n = 120
    attack_n = n - normal_n

    df = pd.DataFrame(
        {
            "Dur": np.concatenate([rng.uniform(0.1, 1.0, normal_n), rng.uniform(2.0, 8.0, attack_n)]),
            "SrcBytes": np.concatenate([rng.integers(100, 600, normal_n), rng.integers(5000, 15000, attack_n)]),
            "DstBytes": np.concatenate([rng.integers(100, 600, normal_n), rng.integers(0, 80, attack_n)]),
            "Rate": np.concatenate([rng.uniform(10, 50, normal_n), rng.uniform(500, 2000, attack_n)]),
            "Temp": np.concatenate([rng.normal(36.8, 0.3, normal_n), rng.normal(39.0, 0.5, attack_n)]),
            "SpO2": np.concatenate([rng.integers(95, 100, normal_n), rng.integers(80, 92, attack_n)]),
            "Proto": np.random.choice(["tcp", "udp", "mqtt"], size=n),
            "SrcMac": ["00:11:22:33:44:55"] * n,
            "Attack_Category": ["Normal"] * normal_n + ["DDoS"] * 30 + ["MITM"] * 30,
            "Label": [0] * normal_n + [1] * attack_n,
        }
    )
    # Inject 1 missing value and 1 infinite value to test sanitization
    df.loc[0, "Rate"] = np.inf
    df.loc[1, "Temp"] = np.nan
    return df


@pytest.fixture
def sample_csv_path(tmp_path, sample_iomt_df):
    path = tmp_path / "sample_iomt.csv"
    sample_iomt_df.to_csv(path, index=False)
    return path
