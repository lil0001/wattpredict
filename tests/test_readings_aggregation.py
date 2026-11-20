from datetime import datetime, timezone

import pytest
from sqlalchemy import text

from app.db import SessionLocal
from app.services.aggregation import run_aggregation
from app.services.csv_import import import_csv

ORG = METER = 987654  # ids de test, n'existent pas en vrai

CSV = (
    b"ts,value_kw\n"
    b"2007-01-01 00:00:00,1.2\n"
    b"2007-01-01 00:01:00,1.3\n"
    b"2007-01-01 00:01:00,1.3\n"
    b"2007-01-01 00:10:00,2.0\n"
    b"2007-01-01 00:11:00,abc\n"
)


def _clean(db):
    for table in ("daily_agg", "hourly_agg", "readings"):
        db.execute(text(f"DELETE FROM {table} WHERE meter_id = :m"), {"m": METER})
    db.commit()


@pytest.fixture
def db():
    with SessionLocal() as s:
        # désactive les clés étrangères pour cette session (ids de test)
        s.execute(text("SET session_replication_role = replica"))
        s.commit()
        _clean(s)
        yield s
        _clean(s)
        s.execute(text("SET session_replication_role = DEFAULT"))
        s.commit()


def test_import_csv_report(db):
    r = import_csv(db, ORG, METER, CSV)
    assert r["rows_in_file"] == 5
    assert r["invalid_rows"] == 1
    assert r["inserted"] == 3
    assert r["duplicates_ignored"] == 0
    assert r["gaps_count"] == 1
    assert r["longest_gap_minutes"] == 9


def test_import_csv_no_duplicates(db):
    import_csv(db, ORG, METER, CSV)
    r = import_csv(db, ORG, METER, CSV)
    assert r["inserted"] == 0
    assert r["duplicates_ignored"] == 3


def test_import_csv_bad_columns(db):
    with pytest.raises(ValueError):
        import_csv(db, ORG, METER, b"a,b\n1,2\n")


def test_aggregation_hourly_and_daily(db):
    import_csv(db, ORG, METER, CSV)
    res = run_aggregation(db, METER)
    assert res == {"hourly_rows": 1, "daily_rows": 1}

    h = db.execute(text(
        "SELECT ts, avg_kw, kwh, n_points, coverage, is_gap "
        "FROM hourly_agg WHERE meter_id = :m"), {"m": METER}).one()
    assert h.ts == datetime(2007, 1, 1, 0, 0, tzinfo=timezone.utc)
    assert h.avg_kw == pytest.approx(1.5)
    assert h.kwh == pytest.approx(0.075)
    assert h.n_points == 3
    assert h.coverage == pytest.approx(3 / 60)
    assert h.is_gap is True

    d = db.execute(text(
        "SELECT n_points, kwh, avg_kw, is_gap "
        "FROM daily_agg WHERE meter_id = :m"), {"m": METER}).one()
    assert d.n_points == 3
    assert d.kwh == pytest.approx(0.075)
    assert d.avg_kw == pytest.approx(1.5)
    assert d.is_gap is True


def test_aggregation_idempotent(db):
    import_csv(db, ORG, METER, CSV)
    run_aggregation(db, METER)
    run_aggregation(db, METER)
    n = db.execute(text(
        "SELECT count(*) FROM hourly_agg WHERE meter_id = :m"),
        {"m": METER}).scalar()
    assert n == 1