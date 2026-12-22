"""Local Holt-Winters Double Exponential Smoothing Forecaster.

Operates 100% locally with NumPy and standard Python math. Zero external APIs.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class SmoothingForecastResult:
    """Output of Holt-Winters double exponential smoothing."""

    fitted: list[float]
    forecast: list[float]
    mape: float
    rmse: float
    level: float
    trend: float


def holt_double_exponential_smoothing(
    series: list[float],
    *,
    alpha: float = 0.35,
    beta: float = 0.15,
    horizon: int = 14,
) -> SmoothingForecastResult:
    """Fit Holt's linear trend exponential smoothing model and project N steps ahead."""
    if not series:
        return SmoothingForecastResult(
            fitted=[],
            forecast=[0.0] * horizon,
            mape=0.0,
            rmse=0.0,
            level=0.0,
            trend=0.0,
        )

    arr = np.asarray(series, dtype=float)
    n = len(arr)
    if n == 1:
        val = max(0.0, float(arr[0]))
        return SmoothingForecastResult(
            fitted=[round(val, 2)],
            forecast=[round(val, 2)] * horizon,
            mape=0.0,
            rmse=0.0,
            level=round(val, 4),
            trend=0.0,
        )

    level = float(arr[0])
    trend = float(arr[1] - arr[0])
    fitted: list[float] = [round(max(0.0, level), 2)]

    for idx in range(1, n):
        value = float(arr[idx])
        last_level = level
        level = alpha * value + (1.0 - alpha) * (level + trend)
        trend = beta * (level - last_level) + (1.0 - beta) * trend
        fitted.append(round(max(0.0, level + trend), 2))

    fitted_arr = np.asarray(fitted, dtype=float)
    errors = arr - fitted_arr
    rmse = float(np.sqrt(np.mean(errors ** 2)))

    non_zero_mask = arr > 0
    if np.any(non_zero_mask):
        mape = float(np.mean(np.abs(errors[non_zero_mask]) / arr[non_zero_mask]) * 100.0)
    else:
        mape = 0.0

    forecast = [round(max(0.0, level + (step * trend)), 2) for step in range(1, horizon + 1)]
    return SmoothingForecastResult(
        fitted=fitted,
        forecast=forecast,
        mape=round(mape, 2),
        rmse=round(rmse, 3),
        level=round(level, 4),
        trend=round(trend, 4),
    )
