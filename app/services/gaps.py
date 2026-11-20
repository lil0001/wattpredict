"""Détection des trous de mesure. Aucune valeur n'est inventée."""
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

MIN_GAP_MINUTES = 2      # écart > 2 min entre deux mesures = trou
MAX_IMPUTE_HOURS = 6     # au-delà de 6 h, on n'impute jamais


def is_imputable(duration_minutes: float) -> bool:
    """Un trou peut être comblé (avec indicateur) seulement s'il fait 6 h ou moins."""
    return duration_minutes <= MAX_IMPUTE_HOURS * 60


def detect_gaps(timestamps: list[datetime],
                min_gap_minutes: float = MIN_GAP_MINUTES) -> list[dict]:
    """Liste des trous entre mesures consécutives."""
    ts = sorted(timestamps)
    gaps = []
    for prev, nxt in zip(ts, ts[1:]):
        minutes = (nxt - prev).total_seconds() / 60
        if minutes > min_gap_minutes:
            gaps.append({
                "start": prev,
                "end": nxt,
                "duration_minutes": minutes,
                "duration_hours": round(minutes / 60, 2),
                "imputable": is_imputable(minutes),
            })
    return gaps


GAPS_SQL = text("""
SELECT prev_ts, ts FROM (
    SELECT ts, lag(ts) OVER (ORDER BY ts) AS prev_ts
    FROM readings WHERE meter_id = :m
) t
WHERE ts - prev_ts > make_interval(mins => :min_gap)
ORDER BY prev_ts
""")


def gap_report(db: Session, meter_id: int,
               min_gap_minutes: int = MIN_GAP_MINUTES) -> dict:
    """Rapport des trous d'un compteur, calculé en SQL (rapide sur 2 M de lignes)."""
    rows = db.execute(GAPS_SQL, {"m": meter_id, "min_gap": min_gap_minutes}).all()
    gaps = []
    for prev_ts, ts in rows:
        minutes = (ts - prev_ts).total_seconds() / 60
        gaps.append({
            "start": prev_ts,
            "end": ts,
            "duration_minutes": minutes,
            "duration_hours": round(minutes / 60, 2),
            "imputable": is_imputable(minutes),
        })
    return {
        "gaps_count": len(gaps),
        "longest_gap_hours": max((g["duration_hours"] for g in gaps), default=0),
        "not_imputable_count": sum(1 for g in gaps if not g["imputable"]),
        "gaps": gaps,
    }