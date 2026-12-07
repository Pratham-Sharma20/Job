"""
Workday CXS HTTP Client with robots.txt fail-closed checking,
transient retry via tenacity, and immediate 403/429 circuit-breaking.
"""

from typing import Any, Dict, Optional
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser
import requests
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from .config import REQUEST_TIMEOUT


class WorkdayClientError(Exception):
    """Base error for Workday CXS client operations."""


class WorkdayBlockedError(WorkdayClientError):
    """Raised when a tenant returns 403, 429, or an anti-bot challenge."""

    def __init__(self, message: str, status_code: Optional[int] = None, retry_after: Optional[str] = None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


class WorkdayInvalidError(WorkdayClientError):
    """Raised when a Workday career site endpoint returns 404 or invalid payload."""


class WorkdayTransientError(WorkdayClientError):
    """Raised on transient network or 5xx errors eligible for retry."""


class WorkdayRobotsDisallowedError(WorkdayClientError):
    """Raised when robots.txt disallows access or cannot be verified (fail-closed)."""


class WorkdayClient:
    """HTTP client for Workday's CXS JSON endpoints."""

    def __init__(self, company: Dict[str, Any], session: Optional[requests.Session] = None):
        self.company = company
        origin = company.get("origin") or f"https://{company['host']}"
        self.origin = origin.rstrip("/")
        self.tenant = company["tenant"]
        self.site = company["site"]
        self.base_url = f"{self.origin}/wday/cxs/{self.tenant}/{self.site}"

        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": "JobDiscoveryBot/1.0",
            }
        )

        self.robot_parser = RobotFileParser()
        self.robot_parser.set_url(urljoin(self.origin + "/", "robots.txt"))
        self._robots_checked = False
        self._robots_loaded = False

    def check_access_policy(self, path: Optional[str] = None) -> bool:
        """
        Checks robots.txt for the target CXS path.
        Fails closed if robots.txt cannot be fetched or explicitly disallows access.
        """
        target_path = path or f"/wday/cxs/{self.tenant}/{self.site}/jobs"
        if not self._robots_checked:
            self._robots_checked = True
            try:
                resp = self.session.get(
                    urljoin(self.origin + "/", "robots.txt"),
                    timeout=REQUEST_TIMEOUT,
                )
                if resp.status_code == 200:
                    self.robot_parser.parse(resp.text.splitlines())
                    self._robots_loaded = True
                elif resp.status_code == 404:
                    # Explicit 404 means no robots.txt restrictions defined
                    self.robot_parser.parse([])
                    self._robots_loaded = True
                else:
                    self._robots_loaded = False
            except Exception:
                self._robots_loaded = False

        if not self._robots_loaded:
            return False

        user_agent = self.session.headers.get("User-Agent", "*")
        return self.robot_parser.can_fetch(user_agent, urljoin(self.origin + "/", target_path.lstrip("/")))

    def _handle_response(self, response: requests.Response) -> Dict[str, Any]:
        status = response.status_code

        if status in (403, 429):
            raise WorkdayBlockedError(
                f"Workday access blocked with HTTP {status} for {self.tenant}/{self.site}",
                status_code=status,
                retry_after=response.headers.get("Retry-After"),
            )

        if status == 404:
            raise WorkdayInvalidError(f"Workday endpoint not found (HTTP 404): {response.url}")

        if status >= 500:
            raise WorkdayTransientError(f"Workday server error HTTP {status}: {response.url}")

        if status != 200:
            raise WorkdayClientError(f"Unexpected HTTP {status} from Workday: {response.url}")

        content_type = (response.headers.get("Content-Type") or "").lower()
        text_preview = (response.text or "")[:300].lower()
        if "text/html" in content_type or "cloudflare" in text_preview or "attention required" in text_preview:
            raise WorkdayBlockedError(
                f"Challenge or HTML interstitial returned by {self.tenant}/{self.site}",
                status_code=status,
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise WorkdayInvalidError(f"Invalid JSON returned by {response.url}: {exc}") from exc

        if not isinstance(data, dict):
            raise WorkdayInvalidError(f"Unexpected JSON root type from {response.url}")

        return data

    @retry(
        retry=retry_if_exception_type(WorkdayTransientError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True,
    )
    def search_jobs(
        self,
        offset: int = 0,
        limit: int = 20,
        search_text: str = "",
        applied_facets: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Fetches a page of job postings from the Workday CXS jobs endpoint."""
        url = f"{self.base_url}/jobs"
        payload = {
            "appliedFacets": applied_facets or {},
            "limit": limit,
            "offset": offset,
            "searchText": search_text,
        }
        try:
            response = self.session.post(url, json=payload, timeout=REQUEST_TIMEOUT)
        except (requests.Timeout, requests.ConnectionError) as exc:
            raise WorkdayTransientError(f"Network error calling {url}: {exc}") from exc
        except requests.RequestException as exc:
            raise WorkdayClientError(f"Request error calling {url}: {exc}") from exc

        return self._handle_response(response)

    @retry(
        retry=retry_if_exception_type(WorkdayTransientError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True,
    )
    def get_job_details(self, external_path: str) -> Dict[str, Any]:
        """Fetches full jobPostingInfo details for a single Workday posting."""
        clean_path = external_path if external_path.startswith("/") else f"/{external_path}"
        url = f"{self.base_url}{clean_path}"
        try:
            response = self.session.get(url, timeout=REQUEST_TIMEOUT)
        except (requests.Timeout, requests.ConnectionError) as exc:
            raise WorkdayTransientError(f"Network error calling {url}: {exc}") from exc
        except requests.RequestException as exc:
            raise WorkdayClientError(f"Request error calling {url}: {exc}") from exc

        return self._handle_response(response)
