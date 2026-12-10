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

    def get_laptop(self, device_id: str) -> dict:
        device_id = device_id.strip()
        url = f"{self.base_url}/api/laptops/{quote(device_id, safe='')}"
        verify: bool | ssl.SSLContext = True
        if self.base_url.startswith("https://") and self.ca_file is not None:
            try:
                verify = ssl.create_default_context(cafile=str(self.ca_file))
            except (OSError, ssl.SSLError) as error:
                raise ApiConnectionError(
                    "Could not load the CA certificate."
                ) from error

        try:
            response = httpx.get(url, timeout=5.0, verify=verify)
            if response.status_code == 404:
                if _is_expected_not_found_payload(response, device_id):
                    raise LaptopNotFoundError("Laptop not found.")
                raise ApiServerError(
                    "The API returned an unexpected HTTP 404 for the laptop lookup route."
                )
            response.raise_for_status()
            payload = response.json()
        except LaptopNotFoundError:
            raise
        except httpx.HTTPStatusError as error:
            raise ApiServerError(
                f"The API returned HTTP {error.response.status_code}."
            ) from error
        except (httpx.RequestError, httpx.InvalidURL) as error:
            raise ApiConnectionError("Could not reach the API.") from error
        except ValueError as error:
            raise ApiServerError("The API returned an invalid response.") from error

        if not isinstance(payload, dict):
            raise ApiServerError("The API returned an invalid response.")
        return payload
