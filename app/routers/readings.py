from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.deps import get_api_key
from app.core.lookup import get_in_org
from app.db import get_db
from app.models.api_key import ApiKey
from app.models.metering import Meter
from app.models.reading import Reading

router = APIRouter(prefix="/readings", tags=["readings"])

MAX_BATCH = 1000


class ReadingIn(BaseModel):
    ts: datetime
    value_kw: float = Field(ge=0)


class ReadingBatch(BaseModel):
    meter_id: int
    readings: list[ReadingIn] = Field(min_length=1, max_length=MAX_BATCH)


class ReadingBatchOut(BaseModel):
    received: int
    inserted: int
    duplicates_ignored: int


@router.post("/batch", response_model=ReadingBatchOut, status_code=201)
def post_batch(
    data: ReadingBatch,
    api_key: ApiKey = Depends(get_api_key),
    db: Session = Depends(get_db),
):
    org_id = api_key.organization_id
    # 404 si le compteur n'appartient pas à l'organisation de la clé
    meter = get_in_org(db, Meter, org_id, data.meter_id, "Compteur")

    rows = []
    for r in data.readings:
        ts = r.ts if r.ts.tzinfo else r.ts.replace(tzinfo=timezone.utc)
        rows.append({
            "organization_id": org_id,
            "meter_id": meter.id,
            "ts": ts,
            "value_kw": r.value_kw,
        })

    stmt = insert(Reading).values(rows).on_conflict_do_nothing(
        index_elements=["meter_id", "ts"])
    result = db.execute(stmt)
    db.commit()

    inserted = result.rowcount
    return ReadingBatchOut(
        received=len(rows),
        inserted=inserted,
        duplicates_ignored=len(rows) - inserted,
    )