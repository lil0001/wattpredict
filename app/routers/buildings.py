from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_membership, require_roles
from app.core.lookup import get_in_org
from app.core.roles import ADMIN, OWNER
from app.db import get_db
from app.models.metering import Building, Meter
from app.models.organization import Membership
from app.schemas.metering import BuildingCreate, BuildingOut

router = APIRouter(prefix="/organizations/{org_id}/buildings", tags=["buildings"])


@router.post("", response_model=BuildingOut, status_code=201)
def create_building(
    org_id: int,
    data: BuildingCreate,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    building = Building(
        organization_id=org_id, name=data.name.strip(), address=data.address
    )
    db.add(building)
    db.commit()
    db.refresh(building)
    return building


@router.get("", response_model=list[BuildingOut])
def list_buildings(
    org_id: int,
    membership: Membership = Depends(get_membership),
    db: Session = Depends(get_db),
):
    return db.scalars(
        select(Building).where(Building.organization_id == org_id).order_by(Building.id)
    ).all()


@router.get("/{building_id}", response_model=BuildingOut)
def get_building(
    org_id: int,
    building_id: int,
    membership: Membership = Depends(get_membership),
    db: Session = Depends(get_db),
):
    return get_in_org(db, Building, org_id, building_id, "Bâtiment")


@router.put("/{building_id}", response_model=BuildingOut)
def update_building(
    org_id: int,
    building_id: int,
    data: BuildingCreate,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    building = get_in_org(db, Building, org_id, building_id, "Bâtiment")
    building.name = data.name.strip()
    building.address = data.address
    db.commit()
    db.refresh(building)
    return building


@router.delete("/{building_id}", status_code=204)
def delete_building(
    org_id: int,
    building_id: int,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    building = get_in_org(db, Building, org_id, building_id, "Bâtiment")
    if db.scalar(select(Meter.id).where(Meter.building_id == building_id).limit(1)):
        raise HTTPException(
            status_code=409, detail="Ce bâtiment contient encore des compteurs"
        )
    db.delete(building)
    db.commit()