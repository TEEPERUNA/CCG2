import ssl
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

    def test_exact_lookup_preserves_configured_path_prefix(self) -> None:
        client = ApiClient("https://example.test/demo")
        laptop = {"device_id": "LT-1042"}
        request = httpx.Request("GET", "https://example.test/demo/api/laptops/LT-1042")
        response = httpx.Response(200, json=laptop, request=request)
        with patch("company_brain_client.api_client.httpx.get", return_value=response) as get:
            self.assertEqual(client.get_laptop("LT-1042"), laptop)
        self.assertEqual(get.call_args.args[0], str(request.url))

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

    def test_guide_search_and_detail_endpoints(self) -> None:
        search_results = [
            {
                "guide_id": "GUIDE-103",
                "title": "After-hours support",
                "version": "1.0",
                "status": "published",
                "snippet": "Use the internal duty queue.",
            }
        ]
        detail = {
            "guide_id": "GUIDE-103",
            "title": "After-hours support",
            "version": "1.0",
            "status": "published",
            "content_md": "# After-hours support",
        }
        search_request = httpx.Request("GET", "https://example.test/api/guides")
        detail_request = httpx.Request(
            "GET", "https://example.test/api/guides/GUIDE-103"
        )
        responses = (
            httpx.Response(200, json=search_results, request=search_request),
            httpx.Response(200, json=detail, request=detail_request),
        )
        with patch("company_brain_client.api_client.httpx.get", side_effect=responses) as get:
            self.assertEqual(self.client.search_guides(" after hours "), search_results)
            self.assertEqual(self.client.get_guide("GUIDE-103"), detail)
        self.assertEqual(get.call_args_list[0].kwargs["params"], {"query": "after hours"})
        self.assertEqual(
            [call.args[0] for call in get.call_args_list],
            [str(search_request.url), str(detail_request.url)],
        )

    def test_exact_guide_id_search_returns_the_matching_guide(self) -> None:
        detail = {
            "guide_id": "GUIDE-103",
            "title": "After-hours support",
            "version": "1.0",
            "status": "published",
            "content_md": "# After-hours support\n\nEscalate eligible cases.",
        }
        request = httpx.Request(
            "GET", "https://example.test/api/guides/GUIDE-103"
        )
        response = httpx.Response(200, json=detail, request=request)
        with patch("company_brain_client.api_client.httpx.get", return_value=response) as get:
            results = self.client.search_guides(" Guide 103 ")

        self.assertEqual(
            results,
            [
                {
                    "guide_id": "GUIDE-103",
                    "title": "After-hours support",
                    "version": "1.0",
                    "status": "published",
                    "snippet": detail["content_md"],
                }
            ],
        )
        self.assertEqual(get.call_args.args[0], str(request.url))

    def test_bare_guide_search_lists_all_effective_guides(self) -> None:
        guides = [
            {"guide_id": "GUIDE-101", "title": "Loan device policy"},
            {"guide_id": "GUIDE-103", "title": "After-hours support"},
        ]
        request = httpx.Request("GET", "https://example.test/api/guides")
        response = httpx.Response(200, json=guides, request=request)
        with patch("company_brain_client.api_client.httpx.get", return_value=response) as get:
            self.assertEqual(self.client.search_guides(" guide "), guides)
        self.assertEqual(get.call_args.kwargs["params"], {"query": ""})

    def test_exact_guide_id_search_returns_no_results_for_missing_guide(self) -> None:
        request = httpx.Request(
            "GET", "https://example.test/api/guides/GUIDE-999"
        )
        response = httpx.Response(
            404,
            json={"detail": "Guide GUIDE-999 not found"},
            request=request,
        )
        with patch("company_brain_client.api_client.httpx.get", return_value=response):
            self.assertEqual(self.client.search_guides("GUIDE-999"), [])

    def test_download_agreement_pdf_resolves_url_against_configured_server(self) -> None:
        pdf_content = b"%PDF-1.7\nexample"
        request = httpx.Request(
            "GET",
            "https://example.test/demo/api/agreements/AGR-002-2026B/pdf",
        )
        tls_context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        response = httpx.Response(
            200,
            content=pdf_content,
            headers={"content-type": "application/pdf"},
            request=request,
        )
        client = ApiClient("https://example.test/demo/", "trusted-ca.crt")
        with (
            patch(
                "company_brain_client.api_client.ssl.create_default_context",
                return_value=tls_context,
            ) as create_context,
            patch("company_brain_client.api_client.httpx.get", return_value=response) as get,
        ):
            self.assertEqual(
                client.download_agreement_pdf("/api/agreements/AGR-002-2026B/pdf"),
                pdf_content,
            )
        create_context.assert_called_once_with(cafile="trusted-ca.crt")
        self.assertEqual(get.call_args.args[0], str(request.url))
        self.assertIs(get.call_args.kwargs["verify"], tls_context)

    def test_download_agreement_pdf_rejects_external_urls_and_invalid_content(self) -> None:
        with patch("company_brain_client.api_client.httpx.get") as get:
            for url in ("https://other.test/agreement.pdf", "//other.test/agreement.pdf"):
                with self.subTest(url=url):
                    with self.assertRaisesRegex(ApiServerError, "outside the configured server"):
                        self.client.download_agreement_pdf(url)
        get.assert_not_called()

        request = httpx.Request(
            "GET", "https://example.test/api/agreements/AGR-1/pdf"
        )
        response = httpx.Response(200, text="<html>Not a PDF</html>", request=request)
        with patch("company_brain_client.api_client.httpx.get", return_value=response):
            with self.assertRaisesRegex(ApiServerError, "invalid PDF"):
                self.client.download_agreement_pdf("/api/agreements/AGR-1/pdf")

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
