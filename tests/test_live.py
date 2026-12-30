"""Live tests: they query the real shops, so a site redesign shows up here."""

import asyncio

import pytest

import server
from mcp import Client


def call(tool, **args):
    async def go():
        async with Client(server.mcp) as c:
            return await c.call_tool(tool, args)

    r = asyncio.run(go())
    assert not r.is_error, r.content
    s = r.structured_content
    return s["result"] if set(s) == {"result"} else s


@pytest.mark.parametrize("query", ["LM358", "IRF4905", "relay", "esp32 c3"])
def test_search(query):
    r = call("search_parts", query=query, in_stock_only=False)
    for store in ("dac", "edison", "pcshop"):
        assert "error" not in r[store], r[store]
        for i in r[store]["items"]:
            assert i["url"].startswith("https://") and i["name"]
    assert r["edison"]["total"] and (query == "esp32 c3" or r["dac"]["total"])


def test_filters():
    r = call("search_parts", query="LM358", max_price=2, limit=1)
    for s in r.values():
        assert len(s["items"]) <= 1
        assert all(i["in_stock"] and i["price_gel"] <= 2 for i in s["items"])


def test_no_results():
    r = call("search_parts", query="zzzzqqq", stores=["dac"])
    assert r == {"dac": {"total": 0, "items": []}}


def test_dac_part():
    r = call("get_part", store="dac", part_id=2114)
    assert "2SK2671" in r["name"] and r["params"]["DC voltage"] == "900.00 V"
    assert r["datasheet"].startswith("https://dac.ge/pdfs/")


def test_edison_part():
    r = call("get_part", store="edison", part_id=5018)
    assert "LM358" in r["name"] and r["price_gel"] > 0 and r["description"]


@pytest.mark.parametrize("store", ["dac", "edison", "pcshop"])
def test_missing_part(store):
    with pytest.raises(AssertionError, match="no product"):
        call("get_part", store=store, part_id=99999999)


@pytest.mark.parametrize("store", ["dac", "edison", "pcshop"])
def test_categories(store):
    r = call("list_categories", store=store)
    assert len(r) > 5 and any(c.get("subcategories") for c in r)


def test_browse_dac():
    r = call("browse_category", store="dac", category=36, subcategory=168, words="P-FET")
    assert r["total"] and all("P-FET" in str(i["params"]) for i in r["items"])


def test_browse_edison():
    r = call("browse_category", store="edison", category=615)
    assert r["total"]


@pytest.mark.parametrize("query", ["hdmi cable", "cable hdmi", "მყარი დისკი"])
def test_search_pcshop(query):
    r = call("search_parts", query=query, stores=["pcshop"])["pcshop"]
    assert r["total"] and all(i["price_gel"] > 0 for i in r["items"])


@pytest.mark.parametrize("lang", ["en", "ka"])
def test_pcshop_browse_and_part(lang):
    def flat(cats):
        return [x for c in cats for x in (c, *flat(c.get("subcategories", [])))]

    cats = flat(call("list_categories", store="pcshop", lang=lang))
    cat = max((c for c in cats if "subcategories" not in c), key=lambda c: c["count"])
    r = call("browse_category", store="pcshop", category=cat["id"], lang=lang)
    assert r["total"] and r["items"][0]["params"]
    p = call("get_part", store="pcshop", part_id=r["items"][0]["id"], lang=lang)
    assert p["name"] == r["items"][0]["name"] and p["price_gel"] > 0 and p["sku"]


def test_one_store_down(monkeypatch):
    monkeypatch.setattr(server, "DAC", "https://dac.invalid")
    r = call("search_parts", query="LM358")
    assert "error" in r["dac"] and r["edison"]["total"]
