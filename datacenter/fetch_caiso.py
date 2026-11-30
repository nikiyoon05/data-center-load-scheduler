"""Download 2025 CAISO hourly day-ahead prices and actual demand from OASIS.

Usage:  python3 datacenter/fetch_caiso.py            (from the repo root)

Writes data/caiso_2025_hourly.csv with one row per UTC hour start:
    time_utc        hour start, UTC
    lmp_dam_np15    day-ahead LMP at TH_NP15_GEN-APND ($/MWh)
    caiso_demand_mw actual hourly integrated load, TAC area "CA ISO-TAC" (MW)

The window is 2025-01-01 08:00 UTC to 2026-01-01 08:00 UTC (8,760 hours), i.e. the
California-local calendar year 2025, the same hours as California_Training_Hourly_2025.xlsx.
Source: CAISO OASIS public API (oasis.caiso.com), queries PRC_LMP (DAM) and SLD_FCST (ACTUAL).
Raw responses are not stored; only the cleaned table is. OASIS rate-limits, so requests are spaced.
"""
import io
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
import subprocess

import pandas as pd

BASE = "https://oasis.caiso.com/oasisapi/SingleZip"
import config

NODE = config.PRICE_NODE
START = config.DATA_START
END = config.DATA_END
CHUNK = timedelta(days=28)
OUT = Path(__file__).resolve().parent.parent / "data" / "caiso_2025_hourly.csv"


def _fmt(t):
    return t.strftime("%Y%m%dT%H:%M-0000")


def _get(url, tries=5):
    # curl is used (not urllib) so the system certificate store is trusted, as in a browser.
    for i in range(tries):
        try:
            data = subprocess.run(["curl", "-sS", "-f", "-m", "120", url], capture_output=True, check=True).stdout
            z = zipfile.ZipFile(io.BytesIO(data))
            names = z.namelist()
            if names and names[0].endswith(".csv"):
                return pd.read_csv(z.open(names[0]))
            raise ValueError("OASIS returned an error payload: " + z.read(names[0]).decode()[:300])
        except (subprocess.CalledProcessError, zipfile.BadZipFile, ValueError) as e:
            print(f"  retry {i + 1}/{tries}: {e}", flush=True)
            time.sleep(10 * (i + 1))
    raise RuntimeError("OASIS request failed: " + url)


def _pull(query_params):
    frames, t = [], START
    while t < END:
        t2 = min(t + CHUNK, END)
        url = f"{BASE}?{query_params}&startdatetime={_fmt(t)}&enddatetime={_fmt(t2)}&resultformat=6"
        print("fetching", t.date(), "->", t2.date(), flush=True)
        frames.append(_get(url))
        time.sleep(6)
        t = t2
    return pd.concat(frames, ignore_index=True)


def main():
    lmp = _pull(f"queryname=PRC_LMP&version=12&market_run_id=DAM&node={NODE}")
    lmp = lmp[lmp["LMP_TYPE"] == "LMP"]
    lmp = lmp.assign(time_utc=pd.to_datetime(lmp["INTERVALSTARTTIME_GMT"], utc=True))
    lmp = lmp.groupby("time_utc")["MW"].mean().rename("lmp_dam_np15")

    dem = _pull("queryname=SLD_FCST&version=1&market_run_id=ACTUAL")
    dem = dem[dem["TAC_AREA_NAME"] == config.DEMAND_AREA]
    dem = dem.assign(time_utc=pd.to_datetime(dem["INTERVALSTARTTIME_GMT"], utc=True))
    dem = dem.groupby("time_utc")["MW"].mean().rename("caiso_demand_mw")

    idx = pd.date_range(START, END, freq="h", inclusive="left", name="time_utc")
    out = pd.concat([lmp, dem], axis=1).reindex(idx)
    OUT.parent.mkdir(exist_ok=True)
    out.to_csv(OUT)
    print(f"wrote {OUT} ({len(out)} rows); missing: {out.isna().sum().to_dict()}")


if __name__ == "__main__":
    main()
