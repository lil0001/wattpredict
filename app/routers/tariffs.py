from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_membership, require_roles
from app.core.lookup import get_in_org
from app.core.roles import ADMIN, OWNER
from app.db import get_db
from app.models.metering import Meter, Tariff
from app.models.organization import Membership
from app.schemas.metering import TariffCreate, TariffOut

router = APIRouter(prefix="/organizations/{org_id}/tariffs", tags=["tariffs"])


@router.post("", response_model=TariffOut, status_code=201)
def create_tariff(
    org_id: int,
    data: TariffCreate,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    tariff = Tariff(
        organization_id=org_id,
        name=data.name.strip(),
        price_peak=data.price_peak,
        price_offpeak=data.price_offpeak,
        peak_start=data.peak_start,
        peak_end=data.peak_end,
    )
    db.add(tariff)
    db.commit()
    db.refresh(tariff)
    return tariff


@router.get("", response_model=list[TariffOut])
def list_tariffs(
    org_id: int,
    membership: Membership = Depends(get_membership),
    db: Session = Depends(get_db),
):
    return db.scalars(
        select(Tariff).where(Tariff.organization_id == org_id).order_by(Tariff.id)
    ).all()


@router.get("/{tariff_id}", response_model=TariffOut)
def get_tariff(
    org_id: int,
    tariff_id: int,
    membership: Membership = Depends(get_membership),
    db: Session = Depends(get_db),
):
    return get_in_org(db, Tariff, org_id, tariff_id, "Tarif")


@router.put("/{tariff_id}", response_model=TariffOut)
def update_tariff(
    org_id: int,
    tariff_id: int,
    data: TariffCreate,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    tariff = get_in_org(db, Tariff, org_id, tariff_id, "Tarif")
    tariff.name = data.name.strip()
    tariff.price_peak = data.price_peak
    tariff.price_offpeak = data.price_offpeak
    tariff.peak_start = data.peak_start
    tariff.peak_end = data.peak_end
    db.commit()
    db.refresh(tariff)
    return tariff


@router.delete("/{tariff_id}", status_code=204)
def delete_tariff(
    org_id: int,
    tariff_id: int,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    tariff = get_in_org(db, Tariff, org_id, tariff_id, "Tarif")
    if db.scalar(select(Meter.id).where(Meter.tariff_id == tariff_id).limit(1)):
        raise HTTPException(
            status_code=409, detail="Ce tarif est utilisé par des compteurs"
        )
    db.delete(tariff)
    db.commit()