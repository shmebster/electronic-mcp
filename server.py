"""MCP server for searching electronic parts in dac.ge, edisonstore.ge and pcshop.ge (read-only)."""

import asyncio
import html
import json
import re
from typing import Annotated, Any, Literal

import httpx
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

DAC = "https://dac.ge"
EDISON = "https://edisonstore.ge"
EDISON_SMART_SEARCH = (
    f"{EDISON}/wp-content/plugins/ajax-search-for-woocommerce-premium"
    "/includes/Engines/TNTSearchMySQL/Endpoints/search.php"
)
PCSHOP = "https://pcshop.ge"

WooStore = Literal["edison", "pcshop"]
Store = Literal["dac", "edison", "pcshop"]
Lang = Literal["en", "ru", "ka"]
Limit = Annotated[int, Field(ge=1, le=50)]

mcp = MCPServer(
    "electronic-parts-ge",
    instructions=(
        "Search electronic parts in three Georgian shops: dac.ge, edisonstore.ge "
        "and pcshop.ge (computers, PC hardware, peripherals, cables, batteries; no bare "
        "electronic components; it writes 'M.2 PCIe', not 'NVMe'). "
        "Prices are in GEL. Start with search_parts, using part numbers or short English "
        "terms (e.g. 'LM358', 'relay 12V'). For passives and other parametric picks "
        "(resistors, capacitors, MOSFETs) on dac.ge, list_categories + browse_category "
        "with `words` works better than search. Use get_part for specs, datasheet and "
        "which dac.ge branches have the part. This server cannot place orders: give the "
        "user product links."
    ),
)


class StoreError(ToolError):
    """A shop could not be reached or answered with something unexpected."""


def client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=25,
        follow_redirects=True,
        headers={"User-Agent": "electronic-parts-mcp/0.1 (personal shopping assistant)"},
    )


async def request(http: httpx.AsyncClient, method: str, url: str, **kw: Any) -> httpx.Response:
    try:
        r = await http.request(method, url, **kw)
        r.raise_for_status()
        return r
    except httpx.HTTPStatusError as e:
        raise StoreError(f"{e.request.url.host} answered HTTP {e.response.status_code}") from e
    except httpx.HTTPError as e:
        raise StoreError(f"{httpx.URL(url).host}: {type(e).__name__} {e}".strip()) from e


async def request_json(http: httpx.AsyncClient, method: str, url: str, **kw: Any) -> Any:
    r = await request(http, method, url, **kw)
    try:
        return r.json()
    except ValueError as e:
        raise StoreError(f"{r.url.host} did not return JSON; the site may have changed") from e


def text(value: str | None) -> str:
    """HTML fragment -> plain text."""
    value = re.sub(r"<(br|/p|/li|/tr|/h\d)[^>]*>", "\n", value or "")
    value = html.unescape(re.sub(r"<[^>]+>", "", value)).replace("\xa0", " ")
    return "\n".join(s for line in value.splitlines() if (s := " ".join(line.split())))


def tokens(query: str) -> list[str]:
    return query.casefold().split()


def compact(d: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in d.items() if v not in (None, "", [], {})}


# --- dac.ge -----------------------------------------------------------------


def dac_item(p: dict[str, Any], lang: Lang) -> dict[str, Any]:
    return compact(
        {
            "store": "dac",
            "id": p["prodId"],
            "name": text(p["prodname"]),
            "price_gel": p["price"],
            "old_price_gel": p.get("oldprice"),
            "in_stock": bool(p["inStock"]),
            "order_multiple": p.get("step") if p.get("step", 1) != 1 else None,
            "url": f"{DAC}/{lang}/?product={p['prodId']}",
        }
    )


async def dac_search(http: httpx.AsyncClient, query: str, lang: Lang) -> list[dict[str, Any]]:
    data = await request_json(
        http, "POST", f"{DAC}/ajax/", params={"search": query}, headers={"Cookie": f"lang={lang}"}
    )
    items = [dac_item(p, lang) for p in data["products"]]
    # The shop also matches descriptions and does not rank: put name matches first.
    words = tokens(query)
    items.sort(key=lambda i: -sum(w in i["name"].casefold() for w in words))
    return items


async def dac_part(http: httpx.AsyncClient, part_id: int, lang: Lang) -> dict[str, Any]:
    url = f"{DAC}/{lang}/"
    page = (await request(http, "GET", url, params={"product": part_id})).text
    # The product is embedded in the page as `result = {...}`.
    m = re.search(r"\bresult = (?=\{)", page)
    if not m:
        raise StoreError(f"dac.ge has no product with id {part_id}")
    p, _ = json.JSONDecoder().raw_decode(page, m.end())
    params = {
        x["parName"]: f"{x['value']} {x.get('unitAbbr', '')}".strip()
        if "value" in x
        else x.get("unitName", "")
        for x in p.get("params", [])
    }
    return compact(
        {
            **dac_item({**p, "prodId": part_id}, lang),
            "in_stock_at": [text(s) for s in p.get("stores", [])],
            "params": params,
            "description": text(p.get("description")),
            "datasheet": f"{DAC}/pdfs/{p['pdf']}" if p.get("pdf") else None,
            "images": [f"{DAC}/{i.removeprefix('../')}" for i in p.get("images", [])],
        }
    )


async def dac_categories(http: httpx.AsyncClient, lang: Lang) -> list[dict[str, Any]]:
    data = await request_json(
        http, "POST", f"{DAC}/ajax/?catalogue", headers={"Cookie": f"lang={lang}"}
    )
    return [
        {
            "id": c["catid"],
            "name": text(c["catname"]),
            "subcategories": [
                {"id": s["subcatid"], "name": text(s["subcatname"])}
                for s in c.get("subcategories", [])
            ],
        }
        for c in data
    ]


async def dac_browse(
    http: httpx.AsyncClient, category: int, subcategory: int | None, lang: Lang
) -> list[dict[str, Any]]:
    form = {"catid": category} | ({"subcatid": subcategory} if subcategory else {})
    data = await request_json(
        http, "POST", f"{DAC}/ajax/?category", data=form, headers={"Cookie": f"lang={lang}"}
    )
    names = {p["parid"]: p["parname"] for p in data.get("params") or []}
    return [
        compact(
            {
                **dac_item(p, lang),
                "params": {
                    names.get(x["parid"], str(x["parid"])): x["value"]
                    for x in p.get("params", [])
                    if x.get("value")
                },
            }
        )
        for p in data["products"]
    ]


# --- WooCommerce shops: edisonstore.ge, pcshop.ge ----------------------------


def woo_api(store: WooStore, lang: Lang) -> str:
    if store == "edison":
        base = EDISON
    else:  # pcshop.ge has English and Georgian versions
        base = f"{PCSHOP}/ka-ge" if lang == "ka" else PCSHOP
    return f"{base}/wp-json/wc/store/v1"


def woo_params(p: dict[str, Any]) -> dict[str, str]:
    return {
        text(a["name"]): ", ".join(text(t["name"]) for t in a["terms"]) for a in p["attributes"]
    }


async def woo_pages(
    http: httpx.AsyncClient, url: str, max_pages: int, **params: Any
) -> list[dict[str, Any]]:
    params = {"per_page": 100, **params}
    r = await request(http, "GET", url, params=params)
    pages = min(int(r.headers.get("x-wp-totalpages", 1)), max_pages)
    rest = await asyncio.gather(
        *(request_json(http, "GET", url, params={**params, "page": n}) for n in range(2, pages + 1))
    )
    return [x for page in [r.json(), *rest] for x in page]


def woo_item(p: dict[str, Any], store: WooStore) -> dict[str, Any]:
    prices = p["prices"]
    scale = 10 ** prices["currency_minor_unit"]
    price, regular = int(prices["price"] or 0) / scale, int(prices["regular_price"] or 0) / scale
    cart = p.get("add_to_cart") or {}
    in_stock = p["is_in_stock"]
    # WooCommerce caps an order at the stock level; 9999 means "not tracked".
    maximum = cart.get("maximum")
    tracked = in_stock and not p.get("sold_individually") and maximum and maximum < 9999
    return compact(
        {
            "store": store,
            "id": p["id"],
            "name": text(p["name"]),
            "price_gel": price or None,
            "old_price_gel": regular if regular > price else None,
            "in_stock": in_stock,
            "max_order_qty": maximum if tracked else None,
            "has_variants": p["type"] == "variable" or None,
            "url": p["permalink"],
        }
    )


async def edison_smart_ids(http: httpx.AsyncClient, query: str) -> list[int]:
    data = await request_json(http, "GET", EDISON_SMART_SEARCH, params={"s": query})
    return [int(s["post_id"]) for s in data["suggestions"] if s.get("type") == "product"]


async def edison_products(http: httpx.AsyncClient, **params: Any) -> list[dict[str, Any]]:
    return await request_json(
        http, "GET", f"{woo_api('edison', 'ka')}/products", params={"per_page": 100, **params}
    )


async def edison_search(http: httpx.AsyncClient, query: str) -> list[dict[str, Any]]:
    # Smart search handles English words and typos; the plain API search returns more
    # exact hits. Either one is enough if the other fails.
    ids, plain = await asyncio.gather(
        edison_smart_ids(http, query), edison_products(http, search=query), return_exceptions=True
    )
    if isinstance(plain, BaseException):
        if isinstance(ids, BaseException):
            raise plain
        plain = []
    if isinstance(ids, BaseException):
        ids = []
    found = {p["id"]: p for p in plain}
    missing = [i for i in ids if i not in found][:100]
    if missing:
        extra = await edison_products(http, include=",".join(map(str, missing)))
        found |= {p["id"]: p for p in extra}
    order = list(dict.fromkeys([*ids, *(p["id"] for p in plain)]))
    items = [woo_item(found[i], "edison") for i in order if i in found]
    words = tokens(query)
    items.sort(key=lambda i: -sum(w in i["name"].casefold() for w in words))
    return items


async def pcshop_search(http: httpx.AsyncClient, query: str, lang: Lang) -> list[dict[str, Any]]:
    # Each language version only finds text in its own language.
    if re.search(r"[ა-ჰ]", query):
        lang = "ka"
    url, words = f"{woo_api('pcshop', lang)}/products", tokens(query)
    found = await woo_pages(http, url, 10, search=query)
    if not found and len(words) > 1:
        # The shop matches the query as one exact phrase, so "cable hdmi" finds nothing:
        # look up one word and check the others here.
        def matches(p: dict[str, Any]) -> bool:
            cats = [c["name"] for c in p["categories"]]
            hay = text(" ".join([p["name"], p["short_description"], *cats, *woo_params(p).values()]))
            return all(w in hay.casefold() for w in words)

        found = await woo_pages(http, url, 10, search=max(words, key=len))
        found = [p for p in found if matches(p)]
    items = [woo_item(p, "pcshop") for p in found]
    items.sort(key=lambda i: -sum(w in i["name"].casefold() for w in words))
    return items


async def woo_part(
    http: httpx.AsyncClient, store: WooStore, part_id: int, lang: Lang
) -> dict[str, Any]:
    try:
        p = await request_json(http, "GET", f"{woo_api(store, lang)}/products/{part_id}")
    except StoreError as e:
        if isinstance(e.__cause__, httpx.HTTPStatusError) and e.__cause__.response.status_code == 404:
            raise StoreError(f"{store} has no product with id {part_id}") from e
        raise
    raw = f"{p['short_description']}\n{p['description']}"
    links = re.findall(r'href="(https?://[^"]+)"', raw)
    return compact(
        {
            **woo_item(p, store),
            "sku": p["sku"],
            "categories": [text(c["name"]) for c in p["categories"]],
            "params": woo_params(p),
            "description": text(raw),
            "links": [html.unescape(u) for u in links],
            "images": [i["src"] for i in p["images"]],
        }
    )


async def woo_categories(
    http: httpx.AsyncClient, store: WooStore, lang: Lang
) -> list[dict[str, Any]]:
    cats = await woo_pages(http, f"{woo_api(store, lang)}/products/categories", 10)
    children: dict[int, list[dict[str, Any]]] = {}
    for c in cats:
        children.setdefault(c["parent"], []).append(c)

    def tree(parent: int) -> list[dict[str, Any]]:
        return [
            compact(
                {
                    "id": c["id"],
                    "name": text(c["name"]),
                    "count": c["count"],
                    "subcategories": tree(c["id"]),
                }
            )
            for c in children.get(parent, [])
        ]

    return tree(0)


async def woo_browse(
    http: httpx.AsyncClient, store: WooStore, category: int, lang: Lang
) -> list[dict[str, Any]]:
    found = await woo_pages(http, f"{woo_api(store, lang)}/products", 10, category=category)
    return [
        compact({**woo_item(p, store), "params": woo_params(p) if store == "pcshop" else None})
        for p in found
    ]


# --- tools ------------------------------------------------------------------


def select(
    items: list[dict[str, Any]], in_stock_only: bool, max_price: float | None, limit: int
) -> dict[str, Any]:
    items = [
        i
        for i in items
        if (i["in_stock"] or not in_stock_only)
        and (max_price is None or i.get("price_gel", 0) <= max_price)
    ]
    return {"total": len(items), "items": items[:limit]}


@mcp.tool()
async def search_parts(
    query: Annotated[str, Field(min_length=2, description="Part number or short term")],
    stores: list[Store] = ["dac", "edison", "pcshop"],
    in_stock_only: bool = True,
    max_price: Annotated[float | None, Field(description="GEL")] = None,
    limit: Annotated[Limit, Field(description="Max items per store")] = 10,
    lang: Annotated[
        Lang, Field(description="Names: dac.ge en/ru/ka, pcshop.ge en/ka, Edison Georgian only")
    ] = "en",
) -> dict[str, Any]:
    """Search all shops at once. Returns name, price in GEL, stock and link per store.

    Part numbers work best. If nothing is found, retry with fewer words or the Georgian
    term. `total` counts all matches; raise `limit` to see more. One shop failing is
    reported as `error` for that shop only: that is not the same as "no results".
    """

    async def one(http: httpx.AsyncClient, store: Store) -> dict[str, Any]:
        try:
            if store == "dac":
                found = await dac_search(http, query, lang)
            elif store == "edison":
                found = await edison_search(http, query)
            else:
                found = await pcshop_search(http, query, lang)
            return select(found, in_stock_only, max_price, limit)
        except StoreError as e:
            return {"error": str(e)}

    stores = list(dict.fromkeys(stores))
    async with client() as http:
        return dict(zip(stores, await asyncio.gather(*(one(http, s) for s in stores))))


@mcp.tool()
async def get_part(store: Store, part_id: int, lang: Lang = "en") -> dict[str, Any]:
    """Full details of one part: specs, description, datasheet, images, stock.

    For dac.ge `in_stock_at` lists the branches that have it.
    """
    async with client() as http:
        if store == "dac":
            return await dac_part(http, part_id, lang)
        return await woo_part(http, store, part_id, lang)


@mcp.tool()
async def list_categories(store: Store, lang: Lang = "en") -> list[dict[str, Any]]:
    """Category tree with ids for browse_category."""
    async with client() as http:
        if store == "dac":
            return await dac_categories(http, lang)
        return await woo_categories(http, store, lang)


@mcp.tool()
async def browse_category(
    store: Store,
    category: int,
    subcategory: Annotated[int | None, Field(description="dac.ge only")] = None,
    words: Annotated[
        str, Field(
            description="Words that must all occur in the name or params. dac.ge writes values "
            "as '10.00 KΩ', '100.00 V', '4.70 pF', e.g. '0805 10.00 KΩ'"
        )
    ] = "",
    in_stock_only: bool = True,
    max_price: Annotated[float | None, Field(description="GEL")] = None,
    limit: Limit = 20,
    lang: Lang = "en",
) -> dict[str, Any]:
    """List parts of a category, cheapest first. dac.ge and pcshop.ge items include
    parameters (voltage, case, memory type...), so `words` can match those too."""
    async with client() as http:
        if store == "dac":
            items = await dac_browse(http, category, subcategory, lang)
        else:
            items = await woo_browse(http, store, subcategory or category, lang)
    wanted = tokens(words)

    def matches(item: dict[str, Any]) -> bool:
        hay = " ".join([item["name"], *item.get("params", {}).values()]).casefold()
        # Whole words, so that "10 k" does not match "110 k".
        return all(re.search(rf"(?<![\w.]){re.escape(w)}(?![\w.])", hay) for w in wanted)

    items = sorted(filter(matches, items), key=lambda i: i.get("price_gel", 0))
    return select(items, in_stock_only, max_price, limit)


if __name__ == "__main__":
    mcp.run()
