# electronic-mcp

**English** | [ქართული](#ქართული)

An [MCP](https://modelcontextprotocol.io) server that lets AI assistants search for electronic
parts in three Georgian shops: [dac.ge](https://dac.ge), [edisonstore.ge](https://edisonstore.ge)
and [pcshop.ge](https://pcshop.ge) (computers, PC hardware, peripherals, cables).

It is read-only: no cart, no orders, no login. Unofficial, not affiliated with any of the shops.

## Tools

| Tool | What it does |
|---|---|
| `search_parts` | Searches all shops at once: price (GEL), stock, link |
| `get_part` | Specs, description, datasheet; for dac.ge also the branches that have the part |
| `list_categories` | Category tree |
| `browse_category` | Parts of a category, cheapest first, with a filter by name and (dac.ge, pcshop.ge) parameters |

Example questions:

- "Find an LM358 in dac.ge and edisonstore.ge. Which one is cheaper?"
- "Which N-channel MOSFETs in SOT-23 does dac.ge have in stock?"
- "Find a 1 TB M.2 SSD at pcshop.ge under 500 GEL"

## Installation

You need [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/shmebster/electronic-mcp.git
```

Claude Code:

```sh
claude mcp add --scope user electronic-parts -- uv run --directory /path/to/electronic-mcp server.py
```

Claude Desktop (`claude_desktop_config.json`). If `uv` is not found, use its full path:

```json
{
  "mcpServers": {
    "electronic-parts": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/electronic-mcp", "server.py"]
    }
  }
}
```

## Tests

The tests query the real shops, so they also show when a site has changed:

```sh
uv run pytest -n 4
```

## Good to know

- **edisonstore.ge**: uses the public WooCommerce Store API and the site's own search. Product names
  are mostly in Georgian. `max_order_qty` is how many pieces the site lets you order, so roughly
  the stock level.
- **dac.ge**: uses the site's undocumented internal requests, which may break if the site changes.
  Product names are available in English, Russian and Georgian.
- **pcshop.ge**: uses the public WooCommerce Store API. Product names are available in English and
  Georgian; `max_order_qty` works as for edisonstore.ge.
- Prices and stock may change: check the product page before buying.
- Meant for individual lookups on a person's request. Please do not use it to bulk-download catalogues.

## License

[MIT](LICENSE)

---

## ქართული

[English](#electronic-mcp) | **ქართული**

[MCP](https://modelcontextprotocol.io) სერვერი, რომლის საშუალებითაც AI ასისტენტს შეუძლია
ელექტრონული კომპონენტების ძებნა სამ ქართულ მაღაზიაში: [dac.ge](https://dac.ge),
[edisonstore.ge](https://edisonstore.ge) და [pcshop.ge](https://pcshop.ge) (კომპიუტერები,
კომპიუტერის ნაწილები, პერიფერია, კაბელები).

სერვერი მხოლოდ ინფორმაციას კითხულობს: არ აქვს კალათა, შეკვეთა და ანგარიშზე შესვლა.
პროექტი არაოფიციალურია და არცერთ მაღაზიასთან არ არის დაკავშირებული.

### ინსტრუმენტები

| ინსტრუმენტი | რას აკეთებს |
|---|---|
| `search_parts` | ეძებს ყველა მაღაზიაში ერთდროულად: ფასი (ლარი), მარაგი, ბმული |
| `get_part` | მახასიათებლები, აღწერა, datasheet; dac.ge-სთვის ასევე ფილიალები, სადაც ნაწილი მარაგშია |
| `list_categories` | კატეგორიების სია |
| `browse_category` | კატეგორიის პროდუქტები ფასის ზრდადობით, ფილტრით სახელისა და (dac.ge, pcshop.ge) პარამეტრების მიხედვით |

კითხვების მაგალითები:

- „მოძებნე LM358 dac.ge-ზე და edisonstore.ge-ზე. სად უფრო იაფია?“
- „რომელი N-არხიანი MOSFET-ებია მარაგში dac.ge-ზე SOT-23 კორპუსით?“
- „მოძებნე 1 TB M.2 SSD pcshop.ge-ზე 500 ლარამდე“

### ინსტალაცია

საჭიროა [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/shmebster/electronic-mcp.git
```

Claude Code:

```sh
claude mcp add --scope user electronic-parts -- uv run --directory /path/to/electronic-mcp server.py
```

Claude Desktop (`claude_desktop_config.json`). თუ `uv` ვერ მოიძებნა, მიუთითეთ მისი სრული მისამართი:

```json
{
  "mcpServers": {
    "electronic-parts": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/electronic-mcp", "server.py"]
    }
  }
}
```

### ტესტები

ტესტები რეალურ მაღაზიებს მიმართავს, ამიტომ საიტის ცვლილებასაც გამოავლენს:

```sh
uv run pytest -n 4
```

### გასათვალისწინებელია

- **edisonstore.ge**: გამოიყენება საჯარო WooCommerce Store API და საიტის საკუთარი ძებნა. პროდუქტების
  სახელები ძირითადად ქართულადაა. `max_order_qty` არის რაოდენობა, რომლის შეკვეთის საშუალებასაც
  საიტი იძლევა, ანუ დაახლოებით მარაგი.
- **dac.ge**: გამოიყენება საიტის დაუდოკუმენტირებელი შიდა მოთხოვნები, რომლებმაც საიტის შეცვლის შემდეგ
  შეიძლება აღარ იმუშაოს. პროდუქტების სახელები ხელმისაწვდომია ქართულად, ინგლისურად და რუსულად.
- **pcshop.ge**: გამოიყენება საჯარო WooCommerce Store API. პროდუქტების სახელები ხელმისაწვდომია
  ქართულად და ინგლისურად; `max_order_qty` იგივეს ნიშნავს, რასაც edisonstore.ge-სთვის.
- ფასი და მარაგი შეიძლება შეიცვალოს: ყიდვამდე გადაამოწმეთ პროდუქტის გვერდზე.
- სერვერი განკუთვნილია ცალკეული ძებნისთვის მომხმარებლის მოთხოვნით. გთხოვთ, ნუ გამოიყენებთ
  კატალოგების მასობრივად ჩამოსატვირთად.

### ლიცენზია

[MIT](LICENSE)
