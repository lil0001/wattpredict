"""python -m scripts.eval_model <meter_id>"""
import sys

from app.db import SessionLocal
from app.ml.baseline import load_hourly
from app.ml.model import evaluate_model

meter_id = int(sys.argv[1])
with SessionLocal() as db:
    s = load_hourly(db, meter_id)
print(f"Compteur {meter_id} : {len(s)} heures, {int(s.isna().sum())} manquantes")
for k, v in evaluate_model(s).items():
    print(f"  {k}: {v:.4f}" if isinstance(v, float) else f"  {k}: {v}")