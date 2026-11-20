"""Évalue la baseline sur un compteur : python -m scripts.eval_baseline <meter_id>"""
import sys

from app.db import SessionLocal
from app.ml.baseline import evaluate_baseline, load_hourly

meter_id = int(sys.argv[1])
with SessionLocal() as db:
    s = load_hourly(db, meter_id)
print(f"Compteur {meter_id} : {len(s)} heures, {int(s.isna().sum())} manquantes")
for k, v in evaluate_baseline(s).items():
    print(f"  {k}: {v:.4f}" if isinstance(v, float) else f"  {k}: {v}")