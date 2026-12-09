import ssl
from pathlib import Path
from urllib.parse import quote

import httpx


class LaptopNotFoundError(Exception):
    pass


class ApiConnectionError(Exception):
    pass


class ApiClient:
    def __init__(self, base_url: str, ca_file: str | Path | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.ca_file = Path(ca_file) if ca_file is not None else None

    def get_laptop(self, device_id: str) -> dict:
        url = f"{self.base_url}/api/laptops/{quote(device_id.strip(), safe='')}"
        verify: bool | ssl.SSLContext = True
        if self.base_url.startswith("https://") and self.ca_file is not None:
            try:
                verify = ssl.create_default_context(cafile=str(self.ca_file))
            except (OSError, ssl.SSLError) as error:
                raise ApiConnectionError("Could not load the CA certificate.") from error

        try:
            response = httpx.get(url, timeout=5.0, verify=verify)
            if response.status_code == 404:
                raise LaptopNotFoundError
            response.raise_for_status()
            payload = response.json()
        except httpx.HTTPStatusError as error:
            raise ApiConnectionError(
                f"The API returned HTTP {error.response.status_code}."
            ) from error
        except (httpx.RequestError, httpx.InvalidURL) as error:
            raise ApiConnectionError("Could not reach the API.") from error
        except ValueError as error:
            raise ApiConnectionError("The API returned an invalid response.") from error

        if not isinstance(payload, dict):
            raise ApiConnectionError("The API returned an invalid response.")
        return payload
