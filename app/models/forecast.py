from datetime import datetime
from sqlalchemy import DateTime, Float, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base


class Forecast(Base):
    __tablename__ = "forecasts"
    __table_args__ = (
        UniqueConstraint("meter_id", "horizon", "target_ts",
                         name="uq_forecasts_meter_horizon_ts"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    meter_id: Mapped[int] = mapped_column(
        ForeignKey("meters.id", ondelete="CASCADE"))
    horizon: Mapped[str] = mapped_column(String(8))  # "24h" ou "7d"
    target_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    value_kw: Mapped[float] = mapped_column(Float)
    lower_kw: Mapped[float] = mapped_column(Float)
    upper_kw: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())


class Anomaly(Base):
    __tablename__ = "anomalies"
    __table_args__ = (
        UniqueConstraint("meter_id", "ts", name="uq_anomalies_meter_ts"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    meter_id: Mapped[int] = mapped_column(
        ForeignKey("meters.id", ondelete="CASCADE"))
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actual_kw: Mapped[float] = mapped_column(Float)
    expected_kw: Mapped[float] = mapped_column(Float)
    residual_kw: Mapped[float] = mapped_column(Float)
    explanation: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())