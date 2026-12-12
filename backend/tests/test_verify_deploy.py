"""The verifier must fail when a request fails, not report "no drafts" (review on #16)."""

import httpx
import pytest

from scripts import verify_deploy
from scripts.verify_deploy import Report, check_no_drafts


def _client(
    failing_query: str | None = None, response: httpx.Response | None = None
) -> httpx.Client:
    """Fake API: each guide search returns 200 [] except `failing_query`, which gets `response`."""

    def handler(request: httpx.Request) -> httpx.Response:
        if failing_query and request.url.params.get("query") == failing_query:
            return response
        return httpx.Response(200, json=[])

    return httpx.Client(base_url="http://api", transport=httpx.MockTransport(handler))


def _row(rep: Report) -> tuple[bool, str]:
    [(ok, text)] = rep.rows[16]
    return ok, text


@pytest.mark.parametrize(
    "response, reason",
    [
        (httpx.Response(503, html="<html><body>Service Unavailable</body></html>"), "HTTP 503"),
        (httpx.Response(503, json={"detail": "database down"}), "HTTP 503"),
        (httpx.Response(200, html="<html>login page</html>"), "HTTP 200 but HTML"),
        (httpx.Response(200, json={"detail": "not a list"}), "HTTP 200 but not a JSON list"),
    ],
    ids=["503-html", "503-json", "200-html", "200-object"],
)
def test_failed_search_fails_the_draft_check(response, reason):
    rep = Report()
    check_no_drafts(_client("Office C", response), rep)  # must not raise
    ok, text = _row(rep)
    assert not ok and "`Office C`" in text and reason in text, text
    assert rep.failed() == 1


def test_successful_empty_lists_pass():
    rep = Report()
    check_no_drafts(_client(), rep)
    assert _row(rep)[0] and rep.failed() == 0


def test_a_returned_draft_fails():
    draft = httpx.Response(
        200, json=[{"guide_id": "GUIDE-101", "version": "3.0", "status": "draft"}]
    )
    rep = Report()
    check_no_drafts(_client("Office C", draft), rep)
    ok, text = _row(rep)
    assert not ok and "GUIDE-101 v3.0" in text


def test_draft_check_passes_against_the_real_api(client):
    rep = Report()
    check_no_drafts(client, rep)  # the FastAPI TestClient is an httpx.Client
    assert _row(rep)[0], _row(rep)


def test_run_exits_non_zero_when_the_api_is_down(capsys):
    down = httpx.MockTransport(lambda request: httpx.Response(503, html="<h1>503</h1>"))
    assert verify_deploy.run("http://api", verify=True, only=[], transport=down) == 1
    assert "**FAIL**" in capsys.readouterr().out
