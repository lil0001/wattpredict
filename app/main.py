import redis
from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session
<<<<<<< HEAD

=======
from fastapi.staticfiles import StaticFiles
>>>>>>> origin/dev
from app.routers import (
    api_keys,
    auth,
    buildings,
    cost,
    forecasts,
    invitations,
    meters,
    organizations,
    readings,
    tariffs,
)
from app.core.config import settings
from app.db import get_db

app = FastAPI(title="WattPredict")
app.include_router(auth.router)
app.include_router(organizations.router)
app.include_router(invitations.router)
app.include_router(api_keys.router)
app.include_router(buildings.router)
app.include_router(tariffs.router)
app.include_router(meters.router)
app.include_router(readings.router)
app.include_router(forecasts.router)
app.include_router(cost.router)



@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    redis.from_url(settings.redis_url).ping()
    return {"status": "ok", "db": "ok", "redis": "ok"}
app.mount("/app", StaticFiles(directory="app/static", html=True), name="app")