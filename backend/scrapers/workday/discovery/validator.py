"""
Workday Company Validator.
Transitions candidates through PENDING -> VERIFYING -> ACTIVE | BLOCKED | INVALID.
Transient errors keep status as PENDING so validation can be retried.
"""

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from db import workday_companies_collection

from ..client import (
    WorkdayBlockedError,
    WorkdayClient,
    WorkdayClientError,
    WorkdayInvalidError,
    WorkdayTransientError,
)


def validate_company(
    company: Dict[str, Any],
    client: Optional[WorkdayClient] = None,
    persist: bool = True,
) -> Dict[str, Any]:
    """
    Verifies robots.txt and performs a 1-item CXS listing probe.
    Sets `verified_at` ONLY on successful ACTIVE validation; sets
    `last_validation_attempt_at` on every attempt.
    """
    wd_client = client or WorkdayClient(company)
    now_utc = datetime.now(timezone.utc)
    career_url = company.get("career_url")

    if persist and career_url:
        workday_companies_collection.update_one(
            {"career_url": career_url},
            {"$set": {"status": "VERIFYING", "last_validation_attempt_at": now_utc}},
        )

    new_status = "INVALID"
    last_error: Optional[str] = None
    retry_after: Optional[str] = None
    verified_at: Optional[datetime] = company.get("verified_at")

    try:
        if not wd_client.check_access_policy():
            new_status = "BLOCKED"
            last_error = "robots.txt disallowed or unavailable"
            verified_at = None
        else:
            data = wd_client.search_jobs(offset=0, limit=1, search_text="")
            if isinstance(data, dict) and "jobPostings" in data:
                new_status = "ACTIVE"
                last_error = None
                verified_at = now_utc
            else:
                new_status = "INVALID"
                last_error = "Missing jobPostings key in CXS response"
                verified_at = None
    except WorkdayBlockedError as err:
        new_status = "BLOCKED"
        last_error = str(err)
        retry_after = err.retry_after
        verified_at = None
    except WorkdayTransientError as err:
        # Keep retryable state instead of permanently marking INVALID
        new_status = "PENDING"
        last_error = str(err)
        verified_at = None
    except (WorkdayInvalidError, WorkdayClientError) as err:
        new_status = "INVALID"
        last_error = str(err)
        verified_at = None
    except Exception as err:
        new_status = "PENDING"
        last_error = str(err)
        verified_at = None

    update_fields: Dict[str, Any] = {
        "status": new_status,
        "last_validation_attempt_at": now_utc,
        "verified_at": verified_at,
        "last_error": last_error,
    }
    if new_status == "BLOCKED":
        update_fields["blocked_at"] = now_utc
        update_fields["retry_after"] = retry_after

    if persist and career_url:
        workday_companies_collection.update_one(
            {"career_url": career_url},
            {"$set": update_fields},
        )

    return {**company, **update_fields}
