"""Request and response schemas (Pydantic) for the supplier directory and the inventory.

The inventory tables are in models.py. These classes are what the API accepts and
returns, so an ORM object never leaves an endpoint.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


# ----------------------------------------------------------------- supplier directory
# Field names, categories and statuses follow supplier-directory/nexova-BRIEFING.md.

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


# ----------------------------------------------------------------- inventory
# Names and values follow inventory/nexova-BRIEFING.md.

class AssetCategory(str, Enum):
    HARDWARE = "hardware"
    PERIPHERALS = "peripherals"
    OFFICE_SUPPLIES = "office_supplies"
    TRAINING_MATERIALS = "training_materials"


class Office(str, Enum):
    VALENCIA = "Valencia"
    MIAMI = "Miami"


class ProductCategory(str, Enum):
    """Material categories of the telemetry BRIEFING."""

    TRAINING_KIT = "training_kit"
    CERTIFICATION = "certification"
    ONBOARDING_EQUIPMENT = "onboarding_equipment"


class ExitType(str, Enum):
    ALLOCATION = "allocation"
    CONSUMPTION = "consumption"


class InventoryRequest(BaseModel):
    # Unknown fields are rejected, so nobody can send current_stock or user_uuid.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class AssetCreate(InventoryRequest):
    name: str = Field(..., min_length=1, max_length=120, examples=["Ergonomic mouse"])
    sku: str = Field(..., min_length=1, max_length=40, examples=["NXV-PER-003"])
    category: AssetCategory = Field(..., examples=["peripherals"])
    office: Office = Field(..., examples=["Valencia"])
    product_category: ProductCategory | None = Field(None, examples=["onboarding_equipment"])
    programme_id: str | None = Field(None, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=60, examples=["onboarding"])
    minimum_stock: int = Field(5, ge=1, le=1_000_000, examples=[5])


class AssetEntryCreate(InventoryRequest):
    asset_id: int = Field(..., gt=0, examples=[1])
    quantity: int = Field(..., gt=0, le=1_000_000, examples=[10])
    supplier: str = Field(..., min_length=1, max_length=120, examples=["TechDistrib Valencia S.L."])
    unit_cost: float | None = Field(None, ge=0, le=1_000_000, allow_inf_nan=False, examples=[12.5],
                                    description="Cost of one unit: EUR in Valencia, USD in Miami")
    office: Office = Field(..., examples=["Valencia"])


class AssetExitCreate(InventoryRequest):
    asset_id: int = Field(..., gt=0, examples=[1])
    quantity: int = Field(..., gt=0, le=1_000_000, examples=[1])
    exit_type: ExitType = Field(..., examples=["allocation"])
    assigned_to: str | None = Field(None, max_length=120, examples=["EMP-0042"])
    office: Office = Field(..., examples=["Valencia"])

    @model_validator(mode="after")
    def assigned_to_matches_exit_type(self) -> "AssetExitCreate":
        if self.exit_type == ExitType.ALLOCATION and not self.assigned_to:
            raise ValueError("assigned_to is required when exit_type is 'allocation'.")
        if self.exit_type == ExitType.CONSUMPTION and self.assigned_to is not None:
            raise ValueError("assigned_to must be null when exit_type is 'consumption'.")
        return self


class AssetSummary(BaseModel):
    """The asset data shown inside each order."""

    id: int
    name: str
    sku: str
    category: AssetCategory
    office: Office
    product_category: ProductCategory | None
    programme_id: str | None
    minimum_stock: int


class AssetResponse(AssetSummary):
    current_stock: int = Field(..., description="Entries minus exits. Calculated, never stored")


class AssetEntryResponse(BaseModel):
    id: int
    asset_id: int
    quantity: int
    supplier: str
    unit_cost: float | None
    office: Office
    created_at: datetime
    user_uuid: str


class AssetEntryCreated(AssetEntryResponse):
    previous_unit_cost: float | None = Field(
        None, description="Average cost of the earlier entries of this asset from this supplier")


class AssetExitResponse(BaseModel):
    id: int
    asset_id: int
    quantity: int
    exit_type: ExitType
    assigned_to: str | None
    office: Office
    created_at: datetime
    user_uuid: str


class InboundOrder(AssetEntryResponse):
    order_type: Literal["inbound"] = "inbound"
    asset: AssetSummary


class OutboundOrder(AssetExitResponse):
    order_type: Literal["outbound"] = "outbound"
    asset: AssetSummary
