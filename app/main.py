import redis
from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.routers import auth, invitations, organizations

from app.core.config import settings
from app.db import get_db

app = FastAPI(title="WattPredict")
app.include_router(auth.router)
app.include_router(organizations.router)
app.include_router(invitations.router)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    redis.from_url(settings.redis_url).ping()
    return {"status": "ok", "db": "ok", "redis": "ok"}