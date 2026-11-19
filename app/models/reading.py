from datetime import datetime
from sqlalchemy import (BigInteger, Boolean, DateTime, Float, ForeignKey,
                        Integer, UniqueConstraint, Index)
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base


class Reading(Base):
    """Mesure brute (une ligne par minute dans le dataset UCI)."""
    __tablename__ = "readings"
    __table_args__ = (
        UniqueConstraint("meter_id", "ts", name="uq_readings_meter_ts"),
        Index("ix_readings_org_meter_ts", "organization_id", "meter_id", "ts"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"))
    meter_id: Mapped[int] = mapped_column(
        ForeignKey("meters.id", ondelete="CASCADE"))
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    value_kw: Mapped[float] = mapped_column(Float)


class HourlyAgg(Base):
    __tablename__ = "hourly_agg"

    meter_id: Mapped[int] = mapped_column(
        ForeignKey("meters.id", ondelete="CASCADE"), primary_key=True)
    ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True)  # début de l'heure
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    avg_kw: Mapped[float | None] = mapped_column(Float, nullable=True)
    kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    n_points: Mapped[int] = mapped_column(Integer, default=0)
    coverage: Mapped[float] = mapped_column(Float, default=0.0)  # n_points / 60
    is_gap: Mapped[bool] = mapped_column(Boolean, default=False)


class DailyAgg(Base):
    __tablename__ = "daily_agg"

    meter_id: Mapped[int] = mapped_column(
        ForeignKey("meters.id", ondelete="CASCADE"), primary_key=True)
    ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True)  # début du jour
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    avg_kw: Mapped[float | None] = mapped_column(Float, nullable=True)
    kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    n_points: Mapped[int] = mapped_column(Integer, default=0)
    coverage: Mapped[float] = mapped_column(Float, default=0.0)  # n_points / 1440
    is_gap: Mapped[bool] = mapped_column(Boolean, default=False)