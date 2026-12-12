import re
import ssl
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit

import httpx


class LaptopNotFoundError(Exception):
    pass


class ApiConnectionError(Exception):
    pass


class ApiServerError(Exception):
    pass


class GuideNotFoundError(Exception):
    pass


def _is_expected_not_found_payload(response: httpx.Response, device_id: str) -> bool:
    content_type = (
        response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    )
    if content_type != "application/json" and not content_type.endswith("+json"):
        return False

    try:
        data = response.json()
    except ValueError:
        return False

    if not isinstance(data, dict):
        return False

    detail = data.get("detail")
    if not isinstance(detail, str):
        return False

    expected_detail = f"Laptop {device_id.strip()} not found"
    return detail.strip().casefold() == expected_detail.casefold()


def _is_expected_guide_not_found_payload(
    response: httpx.Response, guide_id: str
) -> bool:
    content_type = (
        response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    )
    if content_type != "application/json" and not content_type.endswith("+json"):
        return False

    try:
        data = response.json()
    except ValueError:
        return False

    if not isinstance(data, dict):
        return False

    detail = data.get("detail")
    if not isinstance(detail, str):
        return False

    normalized_id = guide_id.strip().upper()
    detail = detail.strip().casefold()
    return detail == f"guide {guide_id.strip()} not found".casefold() or detail.startswith(
        f"no version of {normalized_id} was in force on ".casefold()
    )


class ApiClient:
    def __init__(self, base_url: str, ca_file: str | Path | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.ca_file = Path(ca_file) if ca_file is not None else None

    def _resolve_url(self, url: str) -> str:
        try:
            if url.startswith("/") and not url.startswith("//"):
                resolved_url = f"{self.base_url}{url}"
            else:
                resolved_url = urljoin(f"{self.base_url}/", url)
            base = urlsplit(self.base_url)
            resolved = urlsplit(resolved_url)
            same_origin = (
                base.scheme.casefold(),
                base.hostname,
                base.port,
            ) == (
                resolved.scheme.casefold(),
                resolved.hostname,
                resolved.port,
            )
        except ValueError as error:
            raise ApiServerError("The API returned an invalid URL.") from error

        if (
            not same_origin
            or resolved.username is not None
            or resolved.password is not None
            or resolved.scheme.casefold() not in {"http", "https"}
        ):
            raise ApiServerError("The API returned a URL outside the configured server.")
        return resolved_url

    def _get_response(
        self, path: str, params: dict[str, str] | None = None
    ) -> httpx.Response:
        verify: bool | ssl.SSLContext = True
        if self.base_url.startswith("https://") and self.ca_file is not None:
            try:
                verify = ssl.create_default_context(cafile=str(self.ca_file))
            except (OSError, ssl.SSLError) as error:
                raise ApiConnectionError(
                    "Could not load the CA certificate."
                ) from error

        try:
            return httpx.get(
                self._resolve_url(path),
                params=params,
                timeout=5.0,
                verify=verify,
            )
        except (httpx.RequestError, httpx.InvalidURL) as error:
            raise ApiConnectionError("Could not reach the API.") from error

    @staticmethod
    def _get_payload(response: httpx.Response) -> object:
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise ApiServerError(
                f"The API returned HTTP {error.response.status_code}."
            ) from error

        try:
            return response.json()
        except ValueError as error:
            raise ApiServerError("The API returned an invalid response.") from error

    @staticmethod
    def _require_object(payload: object) -> dict:
        if not isinstance(payload, dict):
            raise ApiServerError("The API returned an invalid response.")
        return payload

    def get_laptop(self, device_id: str) -> dict:
        device_id = device_id.strip()
        response = self._get_response(
            f"/api/laptops/{quote(device_id, safe='')}"
        )
        if response.status_code == 404:
            if _is_expected_not_found_payload(response, device_id):
                raise LaptopNotFoundError("Laptop not found.")
            raise ApiServerError(
                "The API returned an unexpected HTTP 404 for the laptop lookup route."
            )
        return self._require_object(self._get_payload(response))

    def search_customers(self, query: str) -> list[dict]:
        payload = self._get_payload(
            self._get_response("/api/customers", params={"query": query.strip()})
        )
        if not isinstance(payload, list) or not all(
            isinstance(customer, dict) for customer in payload
        ):
            raise ApiServerError("The API returned an invalid customer search response.")
        return payload

    def get_customer(self, customer_id: str) -> dict:
        payload = self._get_payload(
            self._get_response(f"/api/customers/{quote(customer_id.strip(), safe='')}")
        )
        return self._require_object(payload)

    def get_ticket(self, ticket_id: str) -> dict:
        payload = self._get_payload(
            self._get_response(f"/api/tickets/{quote(ticket_id.strip(), safe='')}")
        )
        return self._require_object(payload)

    def search_guides(self, query: str) -> list[dict]:
        normalized_query = query.strip()
        guide_id_match = re.fullmatch(
            r"GUIDE\s*-?\s*(\d+)", normalized_query, flags=re.IGNORECASE
        )
        if guide_id_match:
            guide_id = f"GUIDE-{guide_id_match.group(1)}"
            try:
                guide = self.get_guide(guide_id)
            except GuideNotFoundError:
                return []

            required = ("guide_id", "title", "version", "status", "content_md")
            if not all(isinstance(guide.get(key), str) for key in required):
                raise ApiServerError("The API returned an invalid guide detail response.")
            return [
                {
                    "guide_id": guide["guide_id"],
                    "title": guide["title"],
                    "version": guide["version"],
                    "status": guide["status"],
                    "snippet": guide["content_md"][:240],
                }
            ]

        search_query = "" if normalized_query.casefold() == "guide" else normalized_query
        payload = self._get_payload(
            self._get_response("/api/guides", params={"query": search_query})
        )
        if not isinstance(payload, list) or not all(
            isinstance(guide, dict) for guide in payload
        ):
            raise ApiServerError("The API returned an invalid guide search response.")
        return payload

    def get_guide(self, guide_id: str) -> dict:
        guide_id = guide_id.strip()
        response = self._get_response(
            f"/api/guides/{quote(guide_id, safe='')}"
        )
        if response.status_code == 404:
            if _is_expected_guide_not_found_payload(response, guide_id):
                raise GuideNotFoundError(f"Guide {guide_id} not found.")
        payload = self._get_payload(
            response
        )
        return self._require_object(payload)

    def download_agreement_pdf(self, pdf_url: str) -> bytes:
        response = self._get_response(pdf_url)
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise ApiServerError(
                f"The API returned HTTP {error.response.status_code} for the PDF."
            ) from error

        if not response.content.startswith(b"%PDF"):
            raise ApiServerError("The API returned an invalid PDF response.")
        return response.content
