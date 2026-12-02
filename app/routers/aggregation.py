from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.core.lookup import get_in_org
from app.core.roles import ADMIN, OWNER
from app.db import get_db
from app.models.metering import Meter
from app.models.organization import Membership
from app.services.aggregation import run_aggregation

router = APIRouter(prefix="/organizations/{org_id}/meters/{meter_id}",
                   tags=["aggregation"])


@router.post("/aggregate")
def aggregate(
    org_id: int,
    meter_id: int,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    """Recalcule les agrégats horaires et journaliers du compteur (idempotent)."""
    get_in_org(db, Meter, org_id, meter_id, "Compteur")
    return run_aggregation(db, meter_id)