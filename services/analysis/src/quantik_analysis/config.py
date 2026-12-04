"""Cấu hình engine: mọi hằng số có thể chỉnh nằm ở đây."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import date

DEFAULT_SCORE_WEIGHTS: dict[str, float] = {
    "trend_quality": 0.16,
    "momentum": 0.14,
    "relative_strength": 0.12,
    "cmf": 0.10,
    "vol_calm": 0.08,
    "hmm_regime": 0.10,
    "liquidity": 0.15,
    "data_quality": 0.15,
}

DEFAULT_REGIME_MULTIPLIERS: dict[str, float] = {
    "BULL": 1.08,
    "NEUTRAL": 1.0,
    "UNKNOWN": 1.0,
    "WEAK": 0.92,
    "BEAR": 0.85,
    "CRISIS": 0.70,
}


@dataclass(frozen=True)
class AnalysisConfig:
    exchange: str = "HOSE"
    as_of: date | None = None  # None: không kiểm tra dữ liệu cũ/tương lai (lõi không đọc đồng hồ)
    min_history: int = 120
    max_stale_bdays: int = 5
    horizons: tuple[int, ...] = (5, 10, 21)
    cone_sims: int = 2000
    garch_window: int = 1000
    garch_min_train: int = 250
    garch_refit_every: int = 21
    hmm_min_obs: int = 750
    hmm_refit_every: int = 63
    hmm_n_init: int = 10
    hmm_n_iter: int = 100
    conformal_alpha: float = 0.10
    conformal_cal_max: int = 500
    coverage_tolerance: float = 0.03
    drift_mode: str = "zero"  # "zero" | "momentum"
    drift_shrink: float = 0.25
    var_levels: tuple[float, ...] = (0.95, 0.99)
    min_oos_for_var_gate: int = 500
    prob_horizon: int = 10
    prob_min_samples: int = 15
    account_size_vnd: float = 500_000_000.0
    risk_per_trade: float = 0.02
    max_position_pct: float = 0.15
    max_adv_participation: float = 0.05
    atr_period: int = 14
    stop_atr_mult: float = 2.0
    target_atr_mult: float = 3.0
    min_adv20_vnd: float = 5_000_000_000.0
    score_history_days: int = 756
    score_weights: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_SCORE_WEIGHTS))
    regime_multipliers: dict[str, float] = field(
        default_factory=lambda: dict(DEFAULT_REGIME_MULTIPLIERS)
    )
    validation_horizon: int = 10
    garch_exclude_locks: bool = True  # loại ngày khoá trần/sàn khỏi mẫu fit GARCH

    def fingerprint(self) -> str:
        payload = json.dumps(asdict(self), sort_keys=True, default=str)
        return hashlib.blake2b(payload.encode(), digest_size=8).hexdigest()
