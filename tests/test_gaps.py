from datetime import datetime, timedelta, timezone

from app.services.gaps import MAX_IMPUTE_HOURS, detect_gaps, is_imputable

T0 = datetime(2007, 1, 1, tzinfo=timezone.utc)


def test_pas_de_trou():
    ts = [T0 + timedelta(minutes=i) for i in range(10)]
    assert detect_gaps(ts) == []


def test_petit_trou_imputable():
    ts = [T0, T0 + timedelta(minutes=1), T0 + timedelta(minutes=10)]
    gaps = detect_gaps(ts)
    assert len(gaps) == 1
    assert gaps[0]["duration_minutes"] == 9
    assert gaps[0]["imputable"] is True


def test_trou_de_exactement_6h_imputable():
    ts = [T0, T0 + timedelta(hours=MAX_IMPUTE_HOURS)]
    assert detect_gaps(ts)[0]["imputable"] is True


def test_trou_de_plus_de_6h_non_imputable():
    ts = [T0, T0 + timedelta(hours=6, minutes=1)]
    gaps = detect_gaps(ts)
    assert gaps[0]["imputable"] is False
    assert gaps[0]["duration_hours"] == 6.02


def test_ordre_indifferent():
    ts = [T0 + timedelta(hours=8), T0, T0 + timedelta(minutes=1)]
    gaps = detect_gaps(ts)
    assert len(gaps) == 1
    assert gaps[0]["imputable"] is False


def test_is_imputable():
    assert is_imputable(360) is True
    assert is_imputable(361) is False