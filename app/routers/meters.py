from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.plans import check_meter_quota

from app.core.deps import get_membership, require_roles
from app.core.lookup import get_in_org
from app.core.roles import ADMIN, OWNER
from app.db import get_db
from app.models.metering import Building, Meter, Tariff
from app.models.organization import Membership
from app.schemas.metering import MeterCreate, MeterOut
from app.services.csv_import import import_csv
router = APIRouter(prefix="/organizations/{org_id}/meters", tags=["meters"])


def check_links(db: Session, org_id: int, data: MeterCreate) -> None:
    get_in_org(db, Building, org_id, data.building_id, "Bâtiment")
    if data.tariff_id is not None:
        get_in_org(db, Tariff, org_id, data.tariff_id, "Tarif")


@router.post("", response_model=MeterOut, status_code=201)
def create_meter(
    org_id: int,
    data: MeterCreate,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    check_links(db, org_id, data)
    check_meter_quota(db, org_id)
    meter = Meter(
        organization_id=org_id,
        name=data.name.strip(),
        building_id=data.building_id,
        tariff_id=data.tariff_id,
    )
    db.add(meter)
    db.commit()
    db.refresh(meter)
    return meter


@router.get("", response_model=list[MeterOut])
def list_meters(
    org_id: int,
    building_id: int | None = None,
    membership: Membership = Depends(get_membership),
    db: Session = Depends(get_db),
):
    query = select(Meter).where(Meter.organization_id == org_id)
    if building_id is not None:
        query = query.where(Meter.building_id == building_id)
    return db.scalars(query.order_by(Meter.id)).all()


@router.get("/{meter_id}", response_model=MeterOut)
def get_meter(
    org_id: int,
    meter_id: int,
    membership: Membership = Depends(get_membership),
    db: Session = Depends(get_db),
):
    return get_in_org(db, Meter, org_id, meter_id, "Compteur")


@router.put("/{meter_id}", response_model=MeterOut)
def update_meter(
    org_id: int,
    meter_id: int,
    data: MeterCreate,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    meter = get_in_org(db, Meter, org_id, meter_id, "Compteur")
    check_links(db, org_id, data)
    meter.name = data.name.strip()
    meter.building_id = data.building_id
    meter.tariff_id = data.tariff_id
    db.commit()
    db.refresh(meter)
    return meter


@router.delete("/{meter_id}", status_code=204)
def delete_meter(
    org_id: int,
    meter_id: int,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    meter = get_in_org(db, Meter, org_id, meter_id, "Compteur")
    db.delete(meter)
    db.commit()
    MAX_CSV_BYTES = 100 * 1024 * 1024  # 100 Mo

MAX_CSV_BYTES = 100 * 1024 * 1024  # 100 Mo
@router.post("/{meter_id}/import")
def import_meter_csv(
    org_id: int,
    meter_id: int,
    file: UploadFile = File(...),
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    # 404 si le compteur n'appartient pas à l'organisation
    meter = get_in_org(db, Meter, org_id, meter_id, "Compteur")

    content = file.file.read(MAX_CSV_BYTES + 1)
    if len(content) > MAX_CSV_BYTES:
        raise HTTPException(status_code=413, detail="Fichier trop volumineux (max 100 Mo)")
    if not content:
        raise HTTPException(status_code=400, detail="Fichier vide")

    try:
        return import_csv(db, org_id, meter.id, content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
