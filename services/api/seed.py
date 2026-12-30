"""Load Patricia's current supplier directory into TinyDB.

    uv run seed

Safe to run many times: suppliers already in the database (same name and
country) are skipped, so there are never duplicates.
"""

from __future__ import annotations

from datetime import datetime, timezone

from tinydb import Query

from database import db_path, lock, suppliers_table
from schemas import SupplierCreate

SUPPLIERS_SEED = [
    {"name": "LinkedIn Talent Solutions", "country": "Spain", "categories": ["job_boards"], "monthly_rate": 1200.0, "currency": "EUR", "status": "active", "contract_renewal_date": "2025-03-31", "contact_email": "account@linkedin.com", "notes": "Corporate license for job posting and candidate search."},
    {"name": "InfoJobs Premium", "country": "Spain", "categories": ["job_boards"], "monthly_rate": 490.0, "currency": "EUR", "status": "active", "contract_renewal_date": "2025-06-30", "contact_email": "empresas@infojobs.net"},
    {"name": "Indeed Sponsored", "country": "USA", "categories": ["job_boards"], "monthly_rate": 850.0, "currency": "USD", "status": "active", "contact_email": "sales@indeed.com", "notes": "Pay-per-click campaigns for customer support profiles in Miami."},
    {"name": "Workable", "country": "Spain", "categories": ["ats_software"], "monthly_rate": 299.0, "currency": "EUR", "status": "active", "contract_renewal_date": "2025-09-15", "contact_email": "support@workable.com", "notes": "Primary ATS for the Valencia selection team."},
    {"name": "Greenhouse", "country": "USA", "categories": ["ats_software"], "monthly_rate": 620.0, "currency": "USD", "status": "suspended", "contact_email": "accounts@greenhouse.io", "notes": "Suspended after non-renewal. Sergio is evaluating migrating everything to Workable."},
    {"name": "Thomas International", "country": "Spain", "categories": ["assessment_tools"], "monthly_rate": 380.0, "currency": "EUR", "status": "active", "contract_renewal_date": "2025-12-01", "contact_email": "clientes@thomas.es", "notes": "Personality and aptitude tests for middle-management hiring processes."},
    {"name": "HireVue", "country": "USA", "categories": ["video_interview"], "monthly_rate": 540.0, "currency": "USD", "status": "active", "contract_renewal_date": "2025-08-31", "contact_email": "support@hirevue.com"},
    {"name": "Udemy Business", "country": "Spain", "categories": ["training_platforms"], "monthly_rate": 420.0, "currency": "EUR", "status": "active", "contract_renewal_date": "2026-01-15", "contact_email": "business@udemy.com", "notes": "Licenses for the internal team. Managed by Elena Vargas."},
    {"name": "Coursera for Teams", "country": "USA", "categories": ["training_platforms"], "monthly_rate": 399.0, "currency": "USD", "status": "suspended", "contact_email": "teams@coursera.com", "notes": "Suspended due to low usage. Review before Q4."},
    {"name": "Sage HR", "country": "Spain", "categories": ["payroll_and_hr_software"], "monthly_rate": 310.0, "currency": "EUR", "status": "active", "contract_renewal_date": "2025-10-01", "contact_email": "soporte@sage.com", "notes": "Payroll and personnel management software for the Valencia headquarters."},
    {"name": "Gusto", "country": "USA", "categories": ["payroll_and_hr_software"], "monthly_rate": 280.0, "currency": "USD", "status": "active", "contact_email": "support@gusto.com", "notes": "Payroll management for Miami office employees."},
    {"name": "Checkr", "country": "USA", "categories": ["background_check"], "monthly_rate": 195.0, "currency": "USD", "status": "active", "contract_renewal_date": "2025-11-30", "contact_email": "sales@checkr.com"},
    {"name": "Microsoft 365 Business", "country": "Spain", "categories": ["it_and_software_licenses"], "monthly_rate": 760.0, "currency": "EUR", "status": "active", "contact_email": "enterprise@microsoft.com", "notes": "Licenses for the entire Valencia and Miami workforce."},
    {"name": "Regus Valencia", "country": "Spain", "categories": ["office_and_facilities"], "monthly_rate": 2400.0, "currency": "EUR", "status": "active", "contract_renewal_date": "2025-07-01", "contact_email": "valencia@regus.com", "notes": "Lease for the main Valencia office. Includes meeting room."},
    {"name": "WeWork Miami", "country": "USA", "categories": ["office_and_facilities"], "monthly_rate": 3100.0, "currency": "USD", "status": "active", "contract_renewal_date": "2025-09-30", "contact_email": "miami@wework.com"},
]


def to_document(supplier: SupplierCreate) -> dict:
    """Validated model -> JSON-safe TinyDB document with a system timestamp."""
    doc = supplier.model_dump(mode="json", exclude_none=True)
    doc["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return doc


def seed() -> tuple[int, int]:
    """Insert missing suppliers. Returns (inserted, skipped)."""
    table = suppliers_table()
    q = Query()
    inserted = skipped = 0
    with lock:
        for raw in SUPPLIERS_SEED:
            supplier = SupplierCreate(**raw)  # the seed goes through the same validation as the API
            exists = table.contains((q.name.test(lambda v, n=supplier.name: v.lower() == n.lower()))
                                    & (q.country == supplier.country.value))
            if exists:
                skipped += 1
                continue
            table.insert(to_document(supplier))
            inserted += 1
    return inserted, skipped


def main() -> None:
    inserted, skipped = seed()
    total = len(suppliers_table())
    print(f"Seeding Nexova supplier directory -> {db_path()}")
    print(f"  Inserted: {inserted} supplier(s)")
    print(f"  Skipped (already in the database): {skipped}")
    print(f"  Total suppliers now: {total}")


if __name__ == "__main__":
    main()
