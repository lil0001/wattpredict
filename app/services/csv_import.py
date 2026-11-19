"""Import d'un CSV (ts,value_kw) dans readings, avec rapport des trous."""
import io
import pandas as pd
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from app.models import Reading

BATCH = 5000
GAP_MIN_MINUTES = 2  # un écart > 2 min entre deux mesures est un trou


def import_csv(db: Session, org_id: int, meter_id: int, content: bytes) -> dict:
    df = pd.read_csv(io.BytesIO(content))
    if not {"ts", "value_kw"}.issubset(df.columns):
        raise ValueError("Colonnes attendues : ts, value_kw")

    df["ts"] = pd.to_datetime(df["ts"], errors="coerce", utc=True)
    df["value_kw"] = pd.to_numeric(df["value_kw"], errors="coerce")
    total = len(df)
    df = df.dropna(subset=["ts", "value_kw"])
    invalid = total - len(df)
    df = df.drop_duplicates(subset="ts").sort_values("ts")

    # Trous : écarts entre deux mesures consécutives
    diffs = df["ts"].diff().dt.total_seconds().div(60)
    gaps = df.loc[diffs > GAP_MIN_MINUTES, "ts"]
    gap_sizes = diffs[diffs > GAP_MIN_MINUTES]
    longest = int(gap_sizes.max()) if len(gap_sizes) else 0

    inserted = 0
    rows = [
        {"organization_id": org_id, "meter_id": meter_id,
         "ts": r.ts.to_pydatetime(), "value_kw": float(r.value_kw)}
        for r in df.itertuples()
    ]
    for i in range(0, len(rows), BATCH):
        chunk = rows[i:i + BATCH]
        stmt = insert(Reading).values(chunk).on_conflict_do_nothing(
            index_elements=["meter_id", "ts"])
        result = db.execute(stmt)
        inserted += result.rowcount
    db.commit()

    return {
        "rows_in_file": total,
        "invalid_rows": invalid,
        "inserted": inserted,
        "duplicates_ignored": len(rows) - inserted,
        "gaps_count": int(len(gaps)),
        "longest_gap_minutes": longest,
        "first_ts": df["ts"].min().isoformat() if len(df) else None,
        "last_ts": df["ts"].max().isoformat() if len(df) else None,
    }