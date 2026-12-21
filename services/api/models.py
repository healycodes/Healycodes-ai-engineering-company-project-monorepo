"""Pydantic models for the Nexova supplier directory.

Field names, categories and statuses follow supplier-directory/nexova-BRIEFING.md.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


class Country(str, Enum):
    SPAIN = "Spain"
    USA = "USA"


class Currency(str, Enum):
    EUR = "EUR"
    USD = "USD"


class SupplierStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"


class Category(str, Enum):
    JOB_BOARDS = "job_boards"
    ATS_SOFTWARE = "ats_software"
    ASSESSMENT_TOOLS = "assessment_tools"
    TRAINING_PLATFORMS = "training_platforms"
    PAYROLL_AND_HR_SOFTWARE = "payroll_and_hr_software"
    VIDEO_INTERVIEW = "video_interview"
    BACKGROUND_CHECK = "background_check"
    OFFICE_AND_FACILITIES = "office_and_facilities"
    IT_AND_SOFTWARE_LICENSES = "it_and_software_licenses"


VALID_CATEGORIES = [c.value for c in Category]
VALID_STATUSES = [s.value for s in SupplierStatus]

# Business rule: the contract currency depends on the country.
CURRENCY_BY_COUNTRY = {Country.SPAIN: Currency.EUR, Country.USA: Currency.USD}


class SupplierCreate(BaseModel):
    """What the client sends to register a supplier. `updated_at` and `id` are set by the system."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(..., min_length=1, max_length=120, examples=["Personio"])
    country: Country = Field(..., examples=["Spain"])
    categories: list[Category] = Field(..., min_length=1, examples=[["payroll_and_hr_software"]])
    monthly_rate: float = Field(..., gt=0, examples=[450.0])
    currency: Currency = Field(..., examples=["EUR"])
    status: SupplierStatus = Field(SupplierStatus.ACTIVE, examples=["active"])
    contract_renewal_date: date | None = Field(None, examples=["2026-06-30"])
    contact_email: EmailStr | None = Field(None, examples=["sales@personio.com"])
    notes: str | None = Field(None, max_length=500)

    @field_validator("categories")
    @classmethod
    def no_duplicate_categories(cls, value: list[Category]) -> list[Category]:
        return list(dict.fromkeys(value))

    @model_validator(mode="after")
    def currency_matches_country(self) -> "SupplierCreate":
        expected = CURRENCY_BY_COUNTRY[self.country]
        if self.currency != expected:
            raise ValueError(
                f"Suppliers from {self.country.value} must use {expected.value}, not {self.currency.value}."
            )
        return self


class Supplier(BaseModel):
    """A supplier as returned by the API."""

    id: int
    name: str
    country: Country
    categories: list[Category]
    monthly_rate: float
    currency: Currency
    updated_at: datetime
    status: SupplierStatus
    contract_renewal_date: date | None = None
    contact_email: str | None = None
    notes: str | None = None


class RateUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    monthly_rate: float = Field(..., gt=0, examples=[1290.0])


class StatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: SupplierStatus = Field(..., examples=["suspended"])
