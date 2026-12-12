import asyncio
import json
import os
import re
import sys
from pathlib import Path
from threading import Event
from unittest.mock import Mock

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server.fastmcp.exceptions import ToolError

from flin_gmp_mcp import server
from flin_gmp_mcp.client import BASE_URLS


@pytest.fixture
def recorded(monkeypatch):
    request = Mock(return_value={"results": [], "nextPageToken": "next-page"})
    monkeypatch.setattr(server, "request", request)
    return request


@pytest.mark.parametrize(
    "name,args,service,path",
    [
        ("list_organizations", {}, "admin", "organizations"),
        (
            "get_organization",
            {"organization": "organizations/abc-123"},
            "admin",
            "organizations/abc-123",
        ),
        (
            "list_analytics_account_links",
            {"organization": "abc"},
            "admin",
            "organizations/abc/analyticsAccountLinks",
        ),
        ("list_dv360_partners", {}, "dv360", "partners"),
        ("list_dv360_advertisers", {"partner_id": "1"}, "dv360", "advertisers"),
        ("get_dv360_advertiser", {"advertiser_id": "1"}, "dv360", "advertisers/1"),
        ("list_dv360_campaigns", {"advertiser_id": "1"}, "dv360", "advertisers/1/campaigns"),
        (
            "list_dv360_insertion_orders",
            {"advertiser_id": "1"},
            "dv360",
            "advertisers/1/insertionOrders",
        ),
        ("list_dv360_line_items", {"advertiser_id": "1"}, "dv360", "advertisers/1/lineItems"),
        ("list_dv360_creatives", {"advertiser_id": "1"}, "dv360", "advertisers/1/creatives"),
        ("list_dv360_report_queries", {}, "dbm", "queries"),
        ("list_dv360_reports", {"query_id": "1"}, "dbm", "queries/1/reports"),
        ("get_dv360_report", {"query_id": "1", "report_id": "2"}, "dbm", "queries/1/reports/2"),
        ("list_cm360_profiles", {}, "cm360", "userprofiles"),
        ("list_cm360_advertisers", {"profile_id": "1"}, "cm360", "userprofiles/1/advertisers"),
        ("list_cm360_campaigns", {"profile_id": "1"}, "cm360", "userprofiles/1/campaigns"),
        ("list_cm360_creatives", {"profile_id": "1"}, "cm360", "userprofiles/1/creatives"),
        (
            "get_cm360_creative",
            {"profile_id": "1", "creative_id": "2"},
            "cm360",
            "userprofiles/1/creatives/2",
        ),
        ("list_cm360_reports", {"profile_id": "1"}, "cm360", "userprofiles/1/reports"),
        (
            "list_cm360_report_files",
            {"profile_id": "1", "report_id": "2"},
            "cm360",
            "userprofiles/1/reports/2/files",
        ),
        (
            "get_cm360_report_file",
            {"profile_id": "1", "report_id": "2", "file_id": "3"},
            "cm360",
            "userprofiles/1/reports/2/files/3",
        ),
        ("list_sa360_customers", {}, "sa360", "customers:listAccessibleCustomers"),
        ("list_sa360_custom_columns", {"customer_id": "1"}, "sa360", "customers/1/customColumns"),
        (
            "get_sa360_customer_clients",
            {"customer_id": "1"},
            "sa360",
            "customers/1/searchAds360:search",
        ),
        (
            "get_sa360_campaign_performance",
            {"customer_id": "1", "start_date": "2026-10-01", "end_date": "2026-10-15"},
            "sa360",
            "customers/1/searchAds360:search",
        ),
        (
            "query_sa360",
            {"customer_id": "1", "query": "SELECT campaign.id FROM campaign"},
            "sa360",
            "customers/1/searchAds360:search",
        ),
        (
            "search_sa360_fields",
            {"query": "SELECT name WHERE name LIKE 'metrics.%'"},
            "sa360",
            "searchAds360Fields:search",
        ),
    ],
)
def test_every_data_tool_routes_to_correct_product(recorded, name, args, service, path):
    result = getattr(server, name)(**args, account="work")
    assert recorded.call_args.args == (service, path)
    assert recorded.call_args.kwargs["account"] == "work"
    assert result["data"]["nextPageToken"] == "next-page"
    assert result["ok"] is True
    # Independently validate our route/parameters against Google's published contract.
    contracts = json.loads(
        (Path(__file__).parent / "fixtures/google-discovery-contracts.json").read_text()
    )
    kwargs = recorded.call_args.kwargs
    method = "POST" if "body" in kwargs else "GET"
    matches = [
        entry
        for entry in contracts["services"][service]["methods"]
        if entry["method"] == method
        and re.fullmatch(
            re.sub(r"\\\{[^}]+\\\}", r"[^?]+", re.escape(entry["url"])), BASE_URLS[service] + path
        )
    ]
    assert matches, f"No Google API contract matches {method} {service}/{path}"
    assert any(
        set(kwargs.get("params", {})).issubset(entry["query_parameters"])
        and set(kwargs.get("body", {})).issubset(entry["body_parameters"])
        for entry in matches
    )


def test_list_parameters_and_pagination(recorded):
    server.list_dv360_advertisers(
        "123", page_size=10, page_token="next", filter='entityStatus="ENTITY_STATUS_ACTIVE"'
    )
    assert recorded.call_args.kwargs["params"] == {
        "partnerId": "123",
        "pageSize": 10,
        "pageToken": "next",
        "filter": 'entityStatus="ENTITY_STATUS_ACTIVE"',
    }
    server.list_cm360_campaigns("1", advertiser_id="2", archived=False, page_token="next")
    params = recorded.call_args.kwargs["params"]
    assert params["maxResults"] == 100 and params["advertiserIds"] == "2"
    assert params["archived"] is False and params["pageToken"] == "next"


def test_campaign_query_includes_currency_dates_and_paging(recorded):
    server.get_sa360_campaign_performance(
        "1", "2026-01-01", "2026-01-31", True, page_token="next", login_customer_id="2"
    )
    kwargs = recorded.call_args.kwargs
    assert kwargs["login_customer_id"] == "2"
    assert kwargs["body"]["pageToken"] == "next"
    query = kwargs["body"]["query"]
    assert "customer.currency_code" in query and "metrics.cost_micros" in query
    assert "segments.date FROM" in query
    assert "BETWEEN '2026-01-01' AND '2026-01-31'" in query


@pytest.mark.parametrize(
    "start,end",
    [
        ("2026-02-30", "2026-03-01"),
        ("2026-10-10", "2026-01-01"),
        ("2026-01-01' OR 1=1", "2026-01-31"),
    ],
)
def test_invalid_dates_never_reach_google(recorded, start, end):
    with pytest.raises(ToolError, match="invalid_arguments"):
        server.get_sa360_campaign_performance("1", start, end)
    recorded.assert_not_called()


async def test_schema_annotations_and_validation(recorded):
    tools = await server.mcp.list_tools()
    assert len(tools) == 35
    for tool in tools:
        assert tool.annotations.readOnlyHint is (
            tool.name
            not in {
                "authenticate",
                "start_google_login",
                "create_dv360_report_query",
                "run_dv360_report",
            }
        )
        assert tool.annotations.destructiveHint is False
        if tool.name in {"health_check", "connection_status"}:
            assert tool.annotations.openWorldHint is False
    with pytest.raises(ToolError):
        await server.mcp.call_tool("list_cm360_reports", {"profile_id": "1", "scope": "INVALID"})
    recorded.assert_not_called()


async def test_slow_google_call_does_not_block_health_or_followup(monkeypatch):
    started = Event()
    release = Event()

    def slow_request(*args, **kwargs):
        started.set()
        if not release.wait(timeout=3):
            raise TimeoutError("simulated stalled Google request")
        return {"partners": []}

    monkeypatch.setattr(server, "request", slow_request)
    monkeypatch.setattr(server, "missing_required_env_vars", lambda: ["GOOGLE_CLIENT_ID"])
    for _ in range(3):
        started.clear()
        release.clear()
        pending = asyncio.create_task(server.mcp.call_tool("list_dv360_partners", {}))
        try:
            assert await asyncio.to_thread(started.wait, 1)
            health = await asyncio.wait_for(server.mcp.call_tool("health_check", {}), 1)
            assert "missing_configuration" in str(health)
            assert not pending.done()
        finally:
            release.set()
            await pending


async def test_google_timeout_allows_subsequent_tool_calls(monkeypatch):
    monkeypatch.setattr(server, "request", Mock(side_effect=TimeoutError("private details")))
    with pytest.raises(ToolError, match="request_timeout") as error:
        await server.mcp.call_tool("list_dv360_partners", {})
    assert "private details" not in str(error.value)
    monkeypatch.setattr(server, "request", Mock(return_value={"partners": []}))
    assert await server.mcp.call_tool("list_dv360_partners", {})


async def test_stdio_handshake_and_missing_config_without_google():
    env = {key: value for key, value in os.environ.items() if not key.startswith("GOOGLE_")}
    params = StdioServerParameters(command=sys.executable, args=["-m", "flin_gmp_mcp"], env=env)
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        init = await session.initialize()
        assert init.serverInfo.name == "flin-gmp-mcp"
        listed = await session.list_tools()
        assert len(listed.tools) == 35
        health = await session.call_tool("health_check", {})
        assert not health.isError
        assert "missing_configuration" in health.content[0].text
        failure = await session.call_tool("get_organization", {"organization": "../bad"})
        assert failure.isError
        assert "invalid_arguments" in failure.content[0].text


def test_cm360_creative_filters_and_unmodified_assets(recorded):
    creative = {
        "id": "3",
        "name": "HTML5 banner",
        "type": "HTML5_BANNER",
        "size": {"width": 300, "height": 250},
        "creativeAssets": [
            {"role": "PRIMARY", "assetIdentifier": {"name": "banner.zip", "type": "HTML"}},
            {"role": "BACKUP_IMAGE", "assetIdentifier": {"name": "backup.jpg", "type": "IMAGE"}},
        ],
    }
    recorded.return_value = {"creatives": [creative], "nextPageToken": "next"}
    response = server.list_cm360_creatives(
        "1",
        advertiser_id="2",
        campaign_id="4",
        search="banner*",
        active=False,
        archived=False,
        creative_ids=["3", "5"],
        types=["HTML5_BANNER", "DISPLAY"],
        page_size=10,
        page_token="previous",
        account="work",
    )
    assert recorded.call_args.kwargs["params"] == {
        "advertiserId": "2",
        "campaignId": "4",
        "searchString": "banner*",
        "active": False,
        "archived": False,
        "ids": ["3", "5"],
        "types": ["HTML5_BANNER", "DISPLAY"],
        "maxResults": 10,
        "pageToken": "previous",
    }
    assert response["data"] == {"creatives": [creative], "nextPageToken": "next"}
    recorded.return_value = creative
    assert server.get_cm360_creative("1", "3")["data"] == creative
    recorded.return_value = {"id": "3"}
    assert server.get_cm360_creative("1", "3")["data"] == {"id": "3"}


@pytest.mark.parametrize(
    "kwargs",
    [
        {"profile_id": "../1"},
        {"advertiser_id": ""},
        {"campaign_id": "1/creatives"},
        {"creative_ids": ["1", "../2"]},
        {"page_size": 0},
        {"page_size": 1001},
    ],
)
def test_invalid_creative_filters_do_not_request(recorded, kwargs):
    with pytest.raises(ToolError, match="invalid_arguments"):
        server.list_cm360_creatives(**{"profile_id": "1", **kwargs})
    recorded.assert_not_called()


def test_invalid_creative_id_does_not_request(recorded):
    with pytest.raises(ToolError, match="invalid_arguments"):
        server.get_cm360_creative("1", "2?alt=media")
    recorded.assert_not_called()
