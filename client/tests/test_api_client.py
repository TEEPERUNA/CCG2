import unittest
from unittest.mock import patch

import httpx

from company_brain_client.api_client import (
    ApiClient,
    ApiConnectionError,
    ApiServerError,
    LaptopNotFoundError,
)


class ApiClientTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = ApiClient("https://example.test/")
        self.request = httpx.Request("GET", "https://example.test/api/laptops/LT-0000")

    def test_exact_lookup_returns_the_laptop(self) -> None:
        laptop = {"device_id": "LT-1042"}
        request = httpx.Request("GET", "https://example.test/api/laptops/LT-1042")
        response = httpx.Response(200, json=laptop, request=request)
        with patch("company_brain_client.api_client.httpx.get", return_value=response) as get:
            self.assertEqual(self.client.get_laptop(" LT-1042 "), laptop)
        self.assertEqual(get.call_args.args[0], str(request.url))

    def test_fastapi_laptop_not_found(self) -> None:
        response = httpx.Response(
            404, json={"detail": "Laptop LT-0000 not found"}, request=self.request
        )
        with patch("company_brain_client.api_client.httpx.get", return_value=response):
            with self.assertRaises(LaptopNotFoundError):
                self.client.get_laptop("LT-0000")

    def test_customer_search_uses_organisation_or_id_query(self) -> None:
        customers = [{"customer_id": "CUST-002", "organisation_name": "West Quay Accounting"}]
        request = httpx.Request("GET", "https://example.test/api/customers")
        response = httpx.Response(200, json=customers, request=request)
        with patch("company_brain_client.api_client.httpx.get", return_value=response) as get:
            self.assertEqual(self.client.search_customers(" West Quay "), customers)
        self.assertEqual(get.call_args.args[0], "https://example.test/api/customers")
        self.assertEqual(get.call_args.kwargs["params"], {"query": "West Quay"})

    def test_customer_record_and_ticket_detail_endpoints(self) -> None:
        customer = {
            "customer_id": "CUST-003",
            "organisation_name": "Customer",
            "laptops": [],
            "agreements": [],
            "tickets": [],
        }
        ticket = {
            "ticket_id": "HD-210",
            "device_id": None,
            "laptop": None,
            "description": "A ticket without a laptop.",
            "resolution": None,
        }
        customer_request = httpx.Request(
            "GET", "https://example.test/api/customers/CUST-003"
        )
        ticket_request = httpx.Request("GET", "https://example.test/api/tickets/HD-210")
        responses = (
            httpx.Response(200, json=customer, request=customer_request),
            httpx.Response(200, json=ticket, request=ticket_request),
        )
        with patch("company_brain_client.api_client.httpx.get", side_effect=responses) as get:
            self.assertEqual(self.client.get_customer("CUST-003"), customer)
            self.assertEqual(self.client.get_ticket("HD-210"), ticket)
        self.assertEqual(
            [call.args[0] for call in get.call_args_list],
            [str(customer_request.url), str(ticket_request.url)],
        )

    def test_proxy_or_generic_route_not_found_is_a_server_error(self) -> None:
        responses = (
            httpx.Response(
                404,
                text="<html>Not found</html>",
                headers={"content-type": "text/html"},
                request=self.request,
            ),
            httpx.Response(404, json={"detail": "Not Found"}, request=self.request),
            httpx.Response(
                404,
                json={"detail": "Laptop LT-0001 not found"},
                request=self.request,
            ),
            httpx.Response(
                404,
                text="{",
                headers={"content-type": "application/json"},
                request=self.request,
            ),
        )
        for response in responses:
            with self.subTest(body=response.text):
                with patch("company_brain_client.api_client.httpx.get", return_value=response):
                    with self.assertRaisesRegex(ApiServerError, "HTTP 404"):
                        self.client.get_laptop("LT-0000")

    def test_unreachable_api_is_a_connection_error(self) -> None:
        error = httpx.ConnectError("Connection refused", request=self.request)
        with patch("company_brain_client.api_client.httpx.get", side_effect=error):
            with self.assertRaisesRegex(ApiConnectionError, "Could not reach the API"):
                self.client.get_laptop("LT-0000")
