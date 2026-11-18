from datetime import time

from pydantic import BaseModel, ConfigDict, Field, model_validator


class BuildingCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    address: str | None = Field(default=None, max_length=255)


class BuildingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    address: str | None


class TariffCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    price_peak: float = Field(ge=0)
    price_offpeak: float = Field(ge=0)
    peak_start: time
    peak_end: time

    @model_validator(mode="after")
    def check_hours(self):
        if self.peak_start >= self.peak_end:
            raise ValueError("peak_start doit être avant peak_end")
        return self


class TariffOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    price_peak: float
    price_offpeak: float
    peak_start: time
    peak_end: time


class MeterCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    building_id: int
    tariff_id: int | None = None


class MeterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    building_id: int
    tariff_id: int | None