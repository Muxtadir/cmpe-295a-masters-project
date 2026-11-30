"""UK Bank Holiday calendar for Prophet regressors (Online Retail II: 2009–2011)."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

# Official UK Bank Holidays (England & Wales) covering the Online Retail II date range (2009–2012).
UK_BANK_HOLIDAYS_2009_2012 = {
    # 2009
    "2009-01-01": "New Year's Day",
    "2009-04-10": "Good Friday",
    "2009-04-13": "Easter Monday",
    "2009-05-04": "Early May Bank Holiday",
    "2009-05-25": "Spring Bank Holiday",
    "2009-08-31": "Summer Bank Holiday",
    "2009-12-25": "Christmas Day",
    "2009-12-28": "Boxing Day (substitute)",
    # 2010
    "2010-01-01": "New Year's Day",
    "2010-04-02": "Good Friday",
    "2010-04-05": "Easter Monday",
    "2010-05-03": "Early May Bank Holiday",
    "2010-05-31": "Spring Bank Holiday",
    "2010-08-30": "Summer Bank Holiday",
    "2010-12-27": "Christmas Day (substitute)",
    "2010-12-28": "Boxing Day (substitute)",
    # 2011
    "2011-01-03": "New Year's Day (substitute)",
    "2011-04-22": "Good Friday",
    "2011-04-25": "Easter Monday",
    "2011-04-29": "Royal Wedding Bank Holiday",
    "2011-05-02": "Early May Bank Holiday",
    "2011-05-30": "Spring Bank Holiday",
    "2011-08-29": "Summer Bank Holiday",
    "2011-12-26": "Boxing Day",
    "2011-12-27": "Christmas Day (substitute)",
    # 2012
    "2012-01-02": "New Year's Day (substitute)",
    "2012-04-06": "Good Friday",
    "2012-04-09": "Easter Monday",
    "2012-05-07": "Early May Bank Holiday",
    "2012-06-04": "Spring Bank Holiday",
    "2012-06-05": "Queen's Diamond Jubilee",
    "2012-08-27": "Summer Bank Holiday",
    "2012-12-25": "Christmas Day",
    "2012-12-26": "Boxing Day",
}


def get_uk_bank_holidays_df() -> pd.DataFrame:
    """Return DataFrame with ds (date) and is_holiday (int 1)."""
    dates = pd.to_datetime(list(UK_BANK_HOLIDAYS_2009_2012.keys())).normalize()
    return pd.DataFrame({"ds": dates, "is_holiday": 1}).sort_values("ds").reset_index(drop=True)


def load_holiday_daily_flags(csv_path: str | Path | None = None) -> pd.DataFrame:
    """
    Build one row per calendar day with ``is_holiday`` in {0, 1}.

    For Online Retail II (UK e-commerce), returns authentic UK bank holidays for 2009–2012.
    If a custom valid UK CSV is supplied, loads from it; otherwise uses built-in UK bank holidays.
    Never uses Ecuadorian holidays.
    """
    if csv_path:
        path = Path(csv_path)
        # Avoid legacy Corporacion Favorita Ecuador holidays file
        if path.is_file() and "holidays_events.csv" not in path.name.lower():
            try:
                df = pd.read_csv(path)
                if "ds" in df.columns and "is_holiday" in df.columns:
                    df["ds"] = pd.to_datetime(df["ds"]).dt.normalize()
                    df["is_holiday"] = df["is_holiday"].astype(int)
                    return df.sort_values("ds").reset_index(drop=True)
            except Exception:
                logger.warning("Could not parse custom holiday file %s; using UK bank holidays.", path)

    return get_uk_bank_holidays_df()
