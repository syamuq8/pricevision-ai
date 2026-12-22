"""Concurrent live e-commerce product & price lookup across Indian retailers."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar, copy_context
import json
import re
from typing import Any, Dict, List, Optional
from urllib.parse import quote, quote_plus

import requests
from bs4 import BeautifulSoup

from app.services.catalog_data import KNOWN_BRANDS
from app.services.ml_engine import _extract_model_numbers, text_ml

try:
    from rapidfuzz import fuzz
    HAS_RAPIDFUZZ = True
except Exception:
    HAS_RAPIDFUZZ = False

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
    "Accept-Encoding": "gzip, deflate",
}

_ACCESSORY_WORDS = (
    "back cover", "back case", "silicone case", "flip cover", "leather case",
    "tempered glass", "screen guard", "screen protector", "camera lens protector",
    "charging cable", "usb cable", "adapter only", "watch strap", "watch band",
    "earpad", "ear cushion", "replacement", "dust plug", "sticker", "skin wrap",
    "clone", "dummy", "toy replica",
)


_ALLOW_ACCESSORIES_CTX: ContextVar[bool] = ContextVar("_ALLOW_ACCESSORIES_CTX", default=False)

_ACCESSORY_QUERY_WORDS = (
    "case", "cover", "glass", "protector", "cable", "charger", "strap",
    "band", "skin", "power bank", "powerbank", "adapter", "stand", "holder",
    "mount", "neckband", "earphone", "earphones", "selfie", "accessor",
)


def _is_valid_candidate(
    query_title: str,
    expected_price: float,
    cand_title: str,
    cand_price: float,
) -> float:
    """Return semantic match score (0-100) if candidate genuinely matches query, else 0.0."""
    if not cand_title or cand_price <= 0:
        return 0.0

    q_low = query_title.lower()
    c_low = cand_title.lower()

    # Reject accessories/cases unless user asked for them OR selected Mobile Accessories category
    user_wants_accessory = _ALLOW_ACCESSORIES_CTX.get() or any(w in q_low for w in _ACCESSORY_QUERY_WORDS)
    if not user_wants_accessory and any(bad in c_low for bad in _ACCESSORY_WORDS):
        return 0.0

    # Reject unrealistically cheap outliers (e.g. ₹299 case for a ₹30,000 item)
    if expected_price >= 2500 and cand_price < expected_price * 0.18:
        return 0.0

    # Brand consistency check when query specifies a known brand
    q_brand = text_ml.extract_brand(query_title)
    if q_brand in KNOWN_BRANDS:
        b_low = q_brand.lower()
        if b_low not in c_low:
            if not (b_low in {"nothing", "cmf"} and ("nothing" in c_low or "cmf" in c_low)):
                return 0.0

    # Generation / model-number compatibility check
    q_models = _extract_model_numbers(query_title)
    c_models = _extract_model_numbers(cand_title)
    q_nums = {m for m in q_models if m.isdigit() and 1 <= int(m) <= 99}
    c_nums = {m for m in c_models if m.isdigit() and 1 <= int(m) <= 99}
    # Also extract numeric generation stems from alphanumeric model tokens like "17e" -> "17"
    c_all_nums = c_nums | {
        d for m in c_models
        for d in [re.sub(r"[a-z]+", "", m)]
        if d.isdigit() and 1 <= int(d) <= 99
    }
    if q_nums and c_all_nums and not q_nums.intersection(c_all_nums):
        if not any(
            re.search(
                r"(?<![\d.])\b" + re.escape(n) + r"\b(?![.\d])(?!\s*(?:cm|mm|inch|mah|hz|mp|gb|tb|kg|ml|w))",
                c_low,
            )
            for n in q_nums
        ):
            return 0.0

    q_ver = {m for m in q_models if re.search(r"[a-z]+\d+|\d+[a-z]+", m)}
    c_ver = {m for m in c_models if re.search(r"[a-z]+\d+|\d+[a-z]+", m)}
    if q_ver and c_ver:
        for qv in q_ver:
            if qv not in c_ver:
                qv_pref = re.sub(r"\d+", "", qv)
                qv_is_num_alpha = bool(re.match(r"^\d+[a-z]+$", qv))
                for cv in c_ver:
                    if cv == qv:
                        continue
                    if re.sub(r"\d+", "", cv) == qv_pref:
                        return 0.0
                    # Reject conflicting short generation codes like 2a vs 4b or 3a
                    if qv_is_num_alpha and re.match(r"^\d+[a-z]+$", cv):
                        return 0.0

    # Product-type mismatch guard
    q_type = text_ml.infer_product_type(query_title)
    c_type = text_ml.infer_product_type(cand_title)
    if q_type and c_type and q_type != c_type:
        if {q_type, c_type} not in ({"smartwatch", "watch"}, {"shoes", "footwear"}):
            return 0.0

    if HAS_RAPIDFUZZ:
        token_set = fuzz.token_set_ratio(q_low, c_low)
        token_sort = fuzz.token_sort_ratio(q_low, c_low)
        score = 0.65 * token_set + 0.35 * token_sort
    else:
        q_words = set(re.findall(r"\w+", q_low))
        c_words = set(re.findall(r"\w+", c_low))
        score = (len(q_words.intersection(c_words)) / max(1, len(q_words))) * 100.0

    return score if score >= 48.0 else 0.0


def _pick_best_match(
    query_title: str,
    expected_price: float,
    candidates: List[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    best = None
    best_score = 0.0
    for cand in candidates:
        sc = _is_valid_candidate(
            query_title,
            expected_price,
            cand.get("title", ""),
            float(cand.get("price", 0)),
        )
        # Prefer in-stock items on tie
        if sc > 0:
            bonus = 4.0 if "out" not in cand.get("stock_status", "").lower() else 0.0
            if sc + bonus > best_score:
                best_score = sc + bonus
                best = cand
    return best


def _parse_int_price(text: str) -> Optional[int]:
    digits = re.sub(r"[^\d]", "", text or "")
    return int(digits) if digits else None


def _scrape_flipkart(query_title: str, expected_price: float) -> Optional[Dict[str, Any]]:
    url = f"https://www.flipkart.com/search?q={quote_plus(query_title)}"
    resp = requests.get(url, headers=_HEADERS, timeout=5.5)
    if resp.status_code != 200:
        return None

    soup = BeautifulSoup(resp.text, "html.parser")
    candidates: List[Dict[str, Any]] = []
    for card in soup.select("div[data-id]")[:18]:
        link = card.select_one("a[href*='/p/itm']")
        if not link:
            continue
        href = link.get("href", "")
        full_url = "https://www.flipkart.com" + href.split("&srno=")[0]

        img_el = card.select_one("img[alt]")
        img_alt = (img_el.get("alt") or "").strip() if img_el else ""
        title_el = (
            card.select_one("div.KzDlHZ")
            or card.select_one("div.RG5Slk")
            or card.select_one("a.wjcEIp")
            or card.select_one("a.WKTcLC")
            or card.select_one("a[title]")
        )
        raw_title = (
            (title_el.get("title") or title_el.get_text(" ", strip=True))
            if title_el
            else (img_alt or link.get_text(" ", strip=True))
        ).strip()
        raw_title = re.sub(
            r"^(?:Currently\s+unavailable|Add\s+to\s+Compare|Compare|Bestseller|Top\s+Discount(?:\s+of\s+the\s+Sale)?|Trending|\s)+",
            "",
            raw_title,
            flags=re.I,
        ).strip()

        price_el = card.select_one("div.Nx9bqj")
        mrp_el = card.select_one("div.yRaY8j")
        card_text = card.get_text(" ", strip=True)

        price = _parse_int_price(price_el.get_text()) if price_el else None
        if not price:
            before_exchange = re.split(r"Off on Exchange|Exchange", card_text, flags=re.I)[0]
            matches = re.findall(r"₹\s*([\d,]+)", before_exchange)
            if matches:
                price = _parse_int_price(matches[0])
        if not price:
            continue

        mrp = _parse_int_price(mrp_el.get_text()) if mrp_el else price
        if not mrp or mrp < price:
            mrp = price

        rating_el = card.select_one("div.XQDdHH")
        rating = 4.3
        if rating_el:
            rm = re.search(r"(\d\.\d)", rating_el.get_text())
            if rm:
                rating = float(rm.group(1))

        reviews = 250
        rev_m = re.search(r"([\d,]+)\s*(?:Ratings|Reviews)", card_text, flags=re.I)
        if rev_m:
            reviews = _parse_int_price(rev_m.group(1)) or 250

        stock = "Out of Stock" if "currently unavailable" in card_text.lower() else "In Stock"
        discount = round(((mrp - price) / mrp) * 100) if mrp > price else 0

        candidates.append({
            "site_name": "Flipkart",
            "title": raw_title,
            "price": int(price),
            "original_price": int(mrp),
            "discount": discount,
            "rating": rating,
            "reviews_count": reviews,
            "delivery_charge": "Free" if price >= 500 else "₹40",
            "delivery_date": "In 2 Days",
            "stock_status": stock,
            "url": full_url,
            "is_live": True,
        })

    return _pick_best_match(query_title, expected_price, candidates)


def _scrape_amazon(query_title: str, expected_price: float) -> Optional[Dict[str, Any]]:
    url = f"https://www.amazon.in/s?k={quote_plus(query_title)}"
    resp = requests.get(url, headers=_HEADERS, timeout=5.5)
    if resp.status_code != 200 or len(resp.text) < 5000:
        return None

    soup = BeautifulSoup(resp.text, "html.parser")
    candidates: List[Dict[str, Any]] = []
    asin_cards = soup.select("div[data-component-type='s-search-result'][data-asin]")
    if not asin_cards:
        asin_cards = [
            c for c in soup.select("div[data-asin]")
            if len((c.get("data-asin") or "").strip()) == 10 and c.select_one("h2")
        ]
    for item in asin_cards[:24]:
        asin = (item.get("data-asin") or "").strip()
        if not asin:
            continue

        h2_list = item.select("h2")
        title = " ".join(h.get_text(" ", strip=True) for h in h2_list).strip()
        if not title:
            continue

        price_el = item.select_one(".a-price:not([data-a-strike='true']) .a-offscreen") or item.select_one(".a-price-whole")
        if not price_el:
            continue
        price = _parse_int_price(price_el.get_text())
        if not price:
            continue

        mrp_el = item.select_one(".a-price[data-a-strike='true'] .a-offscreen") or item.select_one(".a-text-price .a-offscreen")
        mrp = _parse_int_price(mrp_el.get_text()) if mrp_el else price
        if not mrp or mrp < price:
            mrp = price

        rating = 4.3
        r_el = item.select_one("span.a-icon-alt")
        if r_el:
            rm = re.search(r"(\d\.\d)", r_el.get_text())
            if rm:
                rating = float(rm.group(1))

        reviews = 320
        rev_el = item.select_one("span.a-size-base.s-underline-text")
        if rev_el:
            reviews = _parse_int_price(rev_el.get_text()) or 320

        discount = round(((mrp - price) / mrp) * 100) if mrp > price else 0
        candidates.append({
            "site_name": "Amazon",
            "title": title,
            "price": int(price),
            "original_price": int(mrp),
            "discount": discount,
            "rating": rating,
            "reviews_count": reviews,
            "delivery_charge": "Free" if price >= 499 else "₹40",
            "delivery_date": "Tomorrow",
            "stock_status": "In Stock",
            "url": f"https://www.amazon.in/dp/{asin}?tag=pricevision_ai-21",
            "is_live": True,
        })

    return _pick_best_match(query_title, expected_price, candidates)


def _scrape_tatacliq(query_title: str, expected_price: float) -> Optional[Dict[str, Any]]:
    api_url = (
        f"https://searchbff.tatacliq.com/products/mpl/search?"
        f"searchText={quote_plus(query_title)}%3Arelevance%3AinStockFlag%3Atrue"
        f"&isKeywordRedirect=false&isKeywordRedirectEnabled=false&channel=WEB&pageSize=12&typeID=all"
    )
    resp = requests.get(api_url, headers={**_HEADERS, "Accept": "application/json"}, timeout=5.5)
    if resp.status_code != 200:
        return None

    data = resp.json()
    candidates: List[Dict[str, Any]] = []
    for item in data.get("searchresult", [])[:12]:
        name = item.get("productname") or ""
        web_url = item.get("webURL") or ""
        price_obj = item.get("price") or {}
        sell = price_obj.get("sellingPrice", {}).get("doubleValue")
        mrp = price_obj.get("mrpPrice", {}).get("doubleValue") or sell
        if not name or not web_url or not sell:
            continue
        price = int(round(float(sell)))
        mrp_i = max(price, int(round(float(mrp))))
        discount = round(((mrp_i - price) / mrp_i) * 100) if mrp_i > price else 0
        rating = float(item.get("averageRating") or 4.3)
        reviews = int(item.get("ratingCount") or 120)
        full_url = web_url if web_url.startswith("http") else f"https://www.tatacliq.com{web_url}"

        candidates.append({
            "site_name": "Tata Cliq",
            "title": name,
            "price": price,
            "original_price": mrp_i,
            "discount": discount,
            "rating": round(rating, 1),
            "reviews_count": reviews,
            "delivery_charge": "Free",
            "delivery_date": "In 3 Days",
            "stock_status": "In Stock",
            "url": full_url,
            "is_live": True,
        })

    return _pick_best_match(query_title, expected_price, candidates)


def _scrape_myntra(query_title: str, expected_price: float) -> Optional[Dict[str, Any]]:
    slug = re.sub(r"[^a-z0-9]+", "-", query_title.lower()).strip("-")
    if not slug:
        return None
    url = f"https://www.myntra.com/{slug}"
    resp = requests.get(url, headers=_HEADERS, timeout=5.5)
    if resp.status_code != 200:
        return None

    m = re.search(r"window\.__myx\s*=\s*(\{.*?\})\s*</script>", resp.text, re.DOTALL)
    if not m:
        return None

    data = json.loads(m.group(1))
    prods = data.get("searchData", {}).get("results", {}).get("products", [])
    candidates: List[Dict[str, Any]] = []
    for p in prods[:15]:
        name = f"{p.get('brand', '')} {p.get('productName', '')}".strip()
        price = p.get("price")
        mrp = p.get("mrp") or price
        landing = p.get("landingPageUrl")
        if not name or not price or not landing:
            continue
        price_i = int(price)
        mrp_i = max(price_i, int(mrp))
        discount = round(((mrp_i - price_i) / mrp_i) * 100) if mrp_i > price_i else 0
        rating = round(float(p.get("rating") or 4.3), 1)
        reviews = int(p.get("ratingCount") or 180)
        full_url = landing if landing.startswith("http") else f"https://www.myntra.com/{landing.lstrip('/')}"

        candidates.append({
            "site_name": "Myntra",
            "title": name,
            "price": price_i,
            "original_price": mrp_i,
            "discount": discount,
            "rating": rating,
            "reviews_count": reviews,
            "delivery_charge": "Free",
            "delivery_date": "In 3 Days",
            "stock_status": "In Stock",
            "url": full_url,
            "is_live": True,
        })

    return _pick_best_match(query_title, expected_price, candidates)


def _scrape_snapdeal(query_title: str, expected_price: float) -> Optional[Dict[str, Any]]:
    url = f"https://www.snapdeal.com/search?keyword={quote_plus(query_title)}"
    resp = requests.get(url, headers=_HEADERS, timeout=5.5)
    if resp.status_code != 200:
        return None

    soup = BeautifulSoup(resp.text, "html.parser")
    candidates: List[Dict[str, Any]] = []
    for card in soup.select(".product-tuple-listing")[:15]:
        t_el = card.select_one(".product-title")
        p_el = card.select_one(".product-price")
        a_el = card.select_one("a[href*='/product/']")
        if not t_el or not p_el or not a_el:
            continue
        price = _parse_int_price(p_el.get_text())
        if not price:
            continue
        mrp_el = card.select_one(".product-desc-price")
        mrp = _parse_int_price(mrp_el.get_text()) if mrp_el else price
        mrp = max(price, mrp or price)
        discount = round(((mrp - price) / mrp) * 100) if mrp > price else 0

        candidates.append({
            "site_name": "Snapdeal",
            "title": t_el.get_text(" ", strip=True),
            "price": price,
            "original_price": mrp,
            "discount": discount,
            "rating": 4.1,
            "reviews_count": 95,
            "delivery_charge": "Free",
            "delivery_date": "In 4 Days",
            "stock_status": "In Stock",
            "url": a_el.get("href"),
            "is_live": True,
        })

    return _pick_best_match(query_title, expected_price, candidates)


def _scrape_firstcry(query_title: str, expected_price: float) -> Optional[Dict[str, Any]]:
    url = f"https://www.firstcry.com/searchv2?q={quote_plus(query_title)}"
    resp = requests.get(url, headers=_HEADERS, timeout=5.5)
    if resp.status_code != 200:
        return None

    soup = BeautifulSoup(resp.text, "html.parser")
    candidates: List[Dict[str, Any]] = []
    for a in soup.select("a[href*='/product-detail']")[:12]:
        href = a.get("href", "")
        full_url = href if href.startswith("http") else f"https:{href}" if href.startswith("//") else f"https://www.firstcry.com{href}"
        parent = a.parent.parent if a.parent else a
        txt = parent.get_text(" ", strip=True)
        title = (a.get("title") or a.get_text(" ", strip=True) or txt[:80]).strip()
        pm = re.findall(r"(?:₹|Rs\.?)\s*([\d,]+)", txt)
        price = _parse_int_price(pm[0]) if pm else None
        if not title or not price:
            continue
        candidates.append({
            "site_name": "FirstCry",
            "title": title,
            "price": price,
            "original_price": price,
            "discount": 0,
            "rating": 4.4,
            "reviews_count": 140,
            "delivery_charge": "Free",
            "delivery_date": "In 3 Days",
            "stock_status": "In Stock",
            "url": full_url,
            "is_live": True,
        })

    return _pick_best_match(query_title, expected_price, candidates)


def _scrape_vijaysales(query_title: str, expected_price: float) -> Optional[Dict[str, Any]]:
    api_url = (
        "https://search.unbxd.io/bb8ef7667d38c04e8a81c80f4a43a998/"
        "ss-unbxd-aapac-prod-vijaysales-magento33881704883825/search"
        f"?q={quote_plus(query_title)}&rows=12"
    )
    resp = requests.get(api_url, headers={**_HEADERS, "Accept": "application/json"}, timeout=5.5)
    if resp.status_code != 200:
        return None

    data = resp.json()
    candidates: List[Dict[str, Any]] = []
    for p in data.get("response", {}).get("products", [])[:12]:
        name = (p.get("title") or "").strip()
        sell = p.get("price") or p.get("sellingPrice")
        mrp = p.get("mrp") or sell
        raw_url = (p.get("productUrl") or p.get("url") or "").strip()
        if not name or not sell or not raw_url:
            continue
        price = int(round(float(sell)))
        mrp_i = max(price, int(round(float(mrp))))
        discount = round(((mrp_i - price) / mrp_i) * 100) if mrp_i > price else 0
        rating = round(float(p.get("aggregateAverageRating") or 4.3), 1)
        reviews = int(p.get("aggregateReviewCount") or p.get("aggregateRatingCount") or 120)
        full_url = raw_url if raw_url.startswith("http") else f"https://www.vijaysales.com/{raw_url.lstrip('/')}"

        candidates.append({
            "site_name": "Vijay Sales",
            "title": name,
            "price": price,
            "original_price": mrp_i,
            "discount": discount,
            "rating": rating,
            "reviews_count": reviews,
            "delivery_charge": "Free",
            "delivery_date": "In 2 Days",
            "stock_status": "In Stock",
            "url": full_url,
            "is_live": True,
        })

    return _pick_best_match(query_title, expected_price, candidates)


_SCRAPERS = {
    "Flipkart": _scrape_flipkart,
    "Amazon": _scrape_amazon,
    "Tata Cliq": _scrape_tatacliq,
    "Vijay Sales": _scrape_vijaysales,
    "Myntra": _scrape_myntra,
    "Snapdeal": _scrape_snapdeal,
    "FirstCry": _scrape_firstcry,
}

_EXECUTOR = ThreadPoolExecutor(max_workers=8)


def _clean_store_query(product_title: str) -> str:
    """Clean slash-separated catalog aliases or long spec parentheses before retailer search."""
    q = (product_title or "").split("/")[0].strip()
    if len(q) > 42:
        q = re.sub(r"\([^)]{8,}\)", " ", q)
    q = re.sub(r"\s+", " ", q).strip(" -|,")
    return q or product_title


async def fetch_live_store_offers(
    product_title: str,
    expected_price: float,
    store_names: List[str],
    category: str = "",
) -> Dict[str, Dict[str, Any]]:
    """Concurrently fetch real product pages and live prices for supported stores."""
    loop = asyncio.get_running_loop()
    target_stores = [name for name in store_names if name in _SCRAPERS]
    if not target_stores:
        return {}

    search_query = _clean_store_query(product_title)
    allow_acc = "accessor" in (category or "").lower()
    if allow_acc and not any(w in search_query.lower() for w in _ACCESSORY_QUERY_WORDS):
        search_query = f"{search_query} mobile cover charger accessory"

    async def _run_one(name: str) -> Optional[Dict[str, Any]]:
        try:
            ctx = copy_context()

            def _invoke():
                _ALLOW_ACCESSORIES_CTX.set(allow_acc)
                return _SCRAPERS[name](search_query, expected_price)

            return await asyncio.wait_for(
                loop.run_in_executor(_EXECUTOR, ctx.run, _invoke),
                timeout=6.0,
            )
        except Exception:
            return None

    results = await asyncio.gather(*(_run_one(name) for name in target_stores))
    return {
        res["site_name"]: res
        for res in results
        if res is not None and res.get("url")
    }
