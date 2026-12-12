import ssl
from pathlib import Path
from urllib.parse import quote

import httpx


class LaptopNotFoundError(Exception):
    pass


class ApiConnectionError(Exception):
    pass


class ApiServerError(Exception):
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


class ApiClient:
    def __init__(self, base_url: str, ca_file: str | Path | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.ca_file = Path(ca_file) if ca_file is not None else None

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
                f"{self.base_url}{path}",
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
