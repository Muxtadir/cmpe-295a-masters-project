"""Daily demand series construction — central daily calendar completion and aggregation.

Ensures that intermittent sales records are reindexed to a continuous, gap-free daily calendar
where missing dates are explicitly populated with demand y = 0.0, is_holiday = 0, and extra
regressors = 0.0. This prevents date misalignment between predictions and ground truth,
and avoids inflating average daily demand by omitting zero-demand days.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def reindex_complete_daily_calendar(
    df: pd.DataFrame,
    *,
    start_date: pd.Timestamp | str | None = None,
    end_date: pd.Timestamp | str | None = None,
) -> pd.DataFrame:
    """
    Reindex a daily DataFrame so that every consecutive calendar day
    between start_date (or min(ds)) and end_date (or max(ds)) exists.

    Missing calendar dates are explicitly filled with:
      - y = 0.0 (zero demand)
      - is_holiday = 0
      - extra regressor columns = 0.0
    """
    if df.empty:
        return df

    out = df.copy()
    out["ds"] = pd.to_datetime(out["ds"]).dt.normalize()

    # Aggregate duplicate intra-day records first
    reserved = {"ds", "y", "is_holiday"}
    extra_cols = [c for c in out.columns if c not in reserved]
    agg: dict[str, str] = {"y": "sum"}
    if "is_holiday" in out.columns:
        out["is_holiday"] = (
            pd.to_numeric(out["is_holiday"], errors="coerce").fillna(0).astype(int).clip(0, 1)
        )
        agg["is_holiday"] = "max"
    for c in extra_cols:
        out[c] = pd.to_numeric(out[c], errors="coerce").fillna(0.0)
        agg[c] = "mean"

    aggregated = out.groupby("ds", as_index=False).agg(agg)

    min_ds = pd.to_datetime(start_date).normalize() if start_date is not None else aggregated["ds"].min()
    max_ds = pd.to_datetime(end_date).normalize() if end_date is not None else aggregated["ds"].max()

    full_dates = pd.date_range(start=min_ds, end=max_ds, freq="D", name="ds")
    full_frame = pd.DataFrame({"ds": full_dates})

    merged = full_frame.merge(aggregated, on="ds", how="left")
    merged["y"] = pd.to_numeric(merged["y"], errors="coerce").fillna(0.0)
    if "is_holiday" in merged.columns:
        merged["is_holiday"] = (
            pd.to_numeric(merged["is_holiday"], errors="coerce").fillna(0).astype(int).clip(0, 1)
        )
    for c in extra_cols:
        merged[c] = pd.to_numeric(merged[c], errors="coerce").fillna(0.0)

    return merged.sort_values("ds").reset_index(drop=True)


def daily_sales_dataframe_from_rows(
    sales_rows: list[Any],
    *,
    complete_calendar: bool = True,
) -> pd.DataFrame:
    """
    Convert raw ORM SalesHistory rows into a daily DataFrame.

    When complete_calendar=True (default), reindexes the series across all consecutive
    calendar days between min(sale_date) and max(sale_date), inserting y = 0.0 on quiet days.
    """
    if not sales_rows:
        return pd.DataFrame(columns=["ds", "y", "is_holiday"])

    records = []
    for r in sales_rows:
        ih = getattr(r, "is_holiday", None)
        ih_val = 0 if ih is None else int(bool(ih))
        records.append(
            {
                "ds": r.sale_date,
                "y": float(r.quantity),
                "is_holiday": ih_val,
            }
        )

    raw = pd.DataFrame(records)
    raw["ds"] = pd.to_datetime(raw["ds"])
    raw["y"] = pd.to_numeric(raw["y"], errors="coerce").fillna(0.0)
    raw["is_holiday"] = (
        pd.to_numeric(raw["is_holiday"], errors="coerce").fillna(0).astype(int).clip(0, 1)
    )

    if complete_calendar:
        return reindex_complete_daily_calendar(raw)

    out = (
        raw.groupby(raw["ds"].dt.normalize(), as_index=False)
        .agg(y=("y", "sum"), is_holiday=("is_holiday", "max"))
        .sort_values("ds")
        .reset_index(drop=True)
    )
    out["ds"] = pd.to_datetime(out["ds"])
    return out


def ensure_daily_aggregated_sales(
    sales_df: pd.DataFrame,
    *,
    complete_calendar: bool = True,
) -> pd.DataFrame:
    """
    Aggregate duplicate dates by summing y; preserve holiday + extra regressors.

    When complete_calendar=True (default), fills any gaps in the calendar series with y = 0.0
    and 0 for regressors, ensuring date-aligned rolling backtest folds.
    """
    if sales_df.empty:
        return sales_df

    if complete_calendar:
        return reindex_complete_daily_calendar(sales_df)

    df = sales_df.copy()
    df["ds"] = pd.to_datetime(df["ds"])
    df["y"] = pd.to_numeric(df["y"], errors="coerce").fillna(0.0)
    reserved = {"ds", "y", "is_holiday"}
    extra_cols = [c for c in df.columns if c not in reserved]
    agg: dict[str, str] = {"y": "sum"}
    if "is_holiday" in df.columns:
        df["is_holiday"] = (
            pd.to_numeric(df["is_holiday"], errors="coerce").fillna(0).astype(int).clip(0, 1)
        )
        agg["is_holiday"] = "max"
    for c in extra_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
        agg[c] = "mean"

    out = (
        df.groupby(df["ds"].dt.normalize(), as_index=False)
        .agg(agg)
        .sort_values("ds")
        .reset_index(drop=True)
    )
    out["ds"] = pd.to_datetime(out["ds"])
    return out
