"""Simule plusieurs compteurs à partir du dataset UCI (une seule maison)."""
from pathlib import Path
import numpy as np
import pandas as pd

SRC = Path("data/household_power_consumption.txt")
OUT = Path("data/simulated")
N_METERS = 5
RNG = np.random.default_rng(42)

df = pd.read_csv(SRC, sep=";", na_values="?", low_memory=False,
                 usecols=["Date", "Time", "Global_active_power"])
df["ts"] = pd.to_datetime(df["Date"] + " " + df["Time"],
                          format="%d/%m/%Y %H:%M:%S")
base = df.set_index("ts")["Global_active_power"].astype(float).dropna()
print("Mesures valides :", len(base))

OUT.mkdir(parents=True, exist_ok=True)
for k in range(1, N_METERS + 1):
    s = base.copy()
    # décalage par multiples de 7 jours (garde le même jour de semaine)
    s.index = s.index + pd.Timedelta(days=7 * (k - 1))
    # taille différente de bâtiment + bruit de 5 %
    scale = RNG.uniform(0.7, 1.8)
    noise = RNG.normal(1.0, 0.05, len(s))
    s = (s * scale * noise).clip(lower=0).round(3)
    out = s.rename("value_kw").rename_axis("ts").reset_index()
    out.to_csv(OUT / f"meter_{k}.csv", index=False)
    print(f"meter_{k}.csv : x{scale:.2f}, {len(out)} lignes")