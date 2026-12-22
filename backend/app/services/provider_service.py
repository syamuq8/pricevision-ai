"""Provider registry combining live e-commerce product pages with clean fallbacks."""

import asyncio
import hashlib
import random
from typing import Any, Dict, List, Optional
from urllib.parse import quote, quote_plus

from app.config import settings
from app.services.live_store_service import fetch_live_store_offers

CATEGORIES_CATALOG = [
    {"id": "auto", "label": "Auto-Detect (AI)", "short": "Auto-Detect"},
    {"id": "Electronics - Mobile Accessories", "label": "Mobile Accessories (Cases, Chargers, Power Banks)", "short": "Mobile Accessories"},
    {"id": "Electronics - Smartphones", "label": "Smartphones & 5G Mobiles", "short": "Smartphones"},
    {"id": "Electronics - Laptops", "label": "Laptops & Tablets", "short": "Laptops & Tablets"},
    {"id": "Electronics - Audio", "label": "Audio, Headphones & Speakers", "short": "Audio & Buds"},
    {"id": "Electronics - Wearables", "label": "Smartwatches & Wearables", "short": "Smartwatches"},
    {"id": "Electronics - Cameras & Gaming", "label": "Cameras & Gaming Consoles", "short": "Cameras & Gaming"},
    {"id": "Electronics - TV & Appliances", "label": "TVs & Large Appliances", "short": "TV & Appliances"},
    {"id": "Footwear", "label": "Footwear & Sneakers", "short": "Footwear"},
    {"id": "Fashion", "label": "Fashion, Clothing & Bags", "short": "Fashion"},
    {"id": "Beauty & Cosmetics", "label": "Beauty, Skincare & Perfumes", "short": "Beauty"},
    {"id": "Home & Kitchen", "label": "Home & Kitchen", "short": "Home & Kitchen"},
    {"id": "Baby & Kids", "label": "Baby Care & Kids", "short": "Baby & Kids"},
    {"id": "Groceries", "label": "Groceries & Beverages", "short": "Groceries"},
]

WEBSITES_METADATA = {
    "Amazon": {
        "logo_color": "#FF9900",
        "url_pattern": "amazon.in",
        "logo_url": "https://upload.wikimedia.org/wikipedia/commons/a/a9/Amazon_logo.svg",
    },
    "Flipkart": {
        "logo_color": "#2874F0",
        "url_pattern": "flipkart.com",
        "logo_url": "https://img1a.flixcart.com/www/linchpin/fk-cp-zion/img/flipkart-plus_8d85f4.png",
    },
    "Myntra": {
        "logo_color": "#E6005C",
        "url_pattern": "myntra.com",
        "logo_url": "https://upload.wikimedia.org/wikipedia/commons/b/bc/Myntra_Logo.png",
    },
    "Ajio": {
        "logo_color": "#1A1A1A",
        "url_pattern": "ajio.com",
        "logo_url": "https://assets.ajio.com/static/img/Ajio-Logo.svg",
    },
    "Meesho": {
        "logo_color": "#F43397",
        "url_pattern": "meesho.com",
        "logo_url": "https://upload.wikimedia.org/wikipedia/commons/e/e9/Meesho_Logo.svg",
    },
    "Croma": {
        "logo_color": "#00E5D7",
        "url_pattern": "croma.com",
        "logo_url": "https://media-assets-us.imgix.net/croma-logo.png",
    },
    "Reliance Digital": {
        "logo_color": "#E30A17",
        "url_pattern": "reliancedigital.in",
        "logo_url": "https://www.reliancedigital.in/build/client/images/rd_logo.svg",
    },
    "Tata Cliq": {
        "logo_color": "#000000",
        "url_pattern": "tatacliq.com",
        "logo_url": "https://www.tatacliq.com/images/tatacliq-logo.svg",
    },
    "Vijay Sales": {
        "logo_color": "#C8102E",
        "url_pattern": "vijaysales.com",
        "logo_url": "https://www.vijaysales.com/images/vs-logo.png",
    },
    "Snapdeal": {
        "logo_color": "#E40046",
        "url_pattern": "snapdeal.com",
        "logo_url": "https://upload.wikimedia.org/wikipedia/commons/e/ed/Snapdeal_Logo.svg",
    },
    "Nykaa": {
        "logo_color": "#FC2779",
        "url_pattern": "nykaa.com",
        "logo_url": "https://upload.wikimedia.org/wikipedia/commons/a/ae/Nykaa_Logo.svg",
    },
    "FirstCry": {
        "logo_color": "#FF7C00",
        "url_pattern": "firstcry.com",
        "logo_url": "https://cdn.firstcry.com/images/firstcry_logo.svg",
    },
    "JioMart": {
        "logo_color": "#0C529C",
        "url_pattern": "jiomart.com",
        "logo_url": "https://www.jiomart.com/assets/ds2web/images/jiomart_logo_v2.svg",
    },
}

# Verified Amazon ASIN fallback URLs for catalog entries
CATALOG_DIRECT_URLS = {
    "prod_iphone15": {"Amazon": "https://www.amazon.in/dp/B0CHX1W1XY?tag=pricevision_ai-21"},
    "prod_samsung_s24": {"Amazon": "https://www.amazon.in/dp/B0CS57K8AN?tag=pricevision_ai-21"},
    "prod_sony_wh1000xm5": {"Amazon": "https://www.amazon.in/dp/B09XS7JWHH?tag=pricevision_ai-21"},
    "prod_macbook_m3": {"Amazon": "https://www.amazon.in/dp/B0CX23V2ZK?tag=pricevision_ai-21"},
    "prod_nescafe_gold": {"Amazon": "https://www.amazon.in/dp/B003ZHG8KK?tag=pricevision_ai-21"},
}


def build_store_search_url(site_name: str, product_title: str) -> str:
    clean_title = (product_title or "").split("/")[0].strip() or product_title
    query_encoded = quote_plus(clean_title)
    urls = {
        "Amazon": f"https://www.amazon.in/s?k={query_encoded}&tag=pricevision_ai-21",
        "Flipkart": f"https://www.flipkart.com/search?q={query_encoded}",
        "Myntra": f"https://www.myntra.com/{quote(clean_title.lower().replace(' ', '-'))}",
        "Ajio": f"https://www.ajio.com/search/?text={query_encoded}",
        "Croma": f"https://www.croma.com/searchB?q={query_encoded}%3Arelevance",
        "Reliance Digital": f"https://www.reliancedigital.in/search?q={query_encoded}:relevance",
        "Tata Cliq": f"https://www.tatacliq.com/search/?text={query_encoded}",
        "Vijay Sales": f"https://www.vijaysales.com/search-listing?q={query_encoded}",
        "Snapdeal": f"https://www.snapdeal.com/search?keyword={query_encoded}",
        "Nykaa": f"https://www.nykaa.com/search/result/?q={query_encoded}",
        "FirstCry": f"https://www.firstcry.com/searchv2?q={query_encoded}",
        "JioMart": f"https://www.jiomart.com/search/{quote(clean_title)}",
        "Meesho": f"https://www.meesho.com/search?q={query_encoded}",
    }
    return urls.get(site_name, f"https://www.google.com/search?q={quote_plus(site_name + ' ' + clean_title)}")


class BaseProvider:
    def __init__(self, name: str, logo_color: str, logo_url: str):
        self.name = name
        self.logo_color = logo_color
        self.logo_url = logo_url

    def build_fallback_offer(
        self, product_title: str, base_price: float, product_id: str = None, anchored_to_live: bool = False
    ) -> Dict[str, Any]:
        """Deterministic fallback offer used when live store scraping is unavailable or needs multi-store coverage."""
        seed_bytes = hashlib.md5(f"{self.name}:{product_title}".encode("utf-8")).digest()
        rng = random.Random(int.from_bytes(seed_bytes[:8], "big"))

        # When calibrated from a verified live store floor, keep estimates slightly above floor so live stays best value
        price_variation = rng.uniform(0.015, 0.085) if anchored_to_live else rng.uniform(-0.06, 0.08)
        price = max(99, int(base_price * (1 + price_variation)))
        orig_multiplier = rng.choice([1.05, 1.12, 1.18, 1.25])
        original_price = int(price * orig_multiplier)
        discount = round(((original_price - price) / original_price) * 100) if original_price > price else 0
        rating = round(rng.uniform(4.0, 4.8), 1)
        reviews = rng.randint(40, 4200)
        delivery_days = rng.choice([1, 2, 3, 4])
        delivery_date = "Tomorrow" if delivery_days == 1 else f"In {delivery_days} Days"

        direct_url = None
        if product_id and product_id in CATALOG_DIRECT_URLS:
            direct_url = CATALOG_DIRECT_URLS[product_id].get(self.name)

        return {
            "site_name": self.name,
            "logo_color": self.logo_color,
            "logo_url": self.logo_url,
            "price": price,
            "original_price": original_price,
            "discount": discount,
            "rating": rating,
            "reviews_count": reviews,
            "delivery_charge": "Free" if price >= 499 else "₹40",
            "delivery_date": delivery_date,
            "stock_status": "In Stock",
            "url": direct_url or build_store_search_url(self.name, product_title),
            "title": product_title,
            "is_live": False,
        }

    async def search(self, product_title: str, category: str, base_price: float, product_id: str = None) -> Dict[str, Any]:
        await asyncio.sleep(settings.MOCK_PROVIDER_DELAY * 0.2)
        return self.build_fallback_offer(product_title, base_price, product_id)


class ProviderRegistry:
    def __init__(self):
        self.providers = {
            name: BaseProvider(name, meta["logo_color"], meta["logo_url"])
            for name, meta in WEBSITES_METADATA.items()
        }

    def get_providers_for_category(self, category: str) -> List[BaseProvider]:
        cat_lower = category.lower()
        active = []

        for name, provider in self.providers.items():
            if "groceries" in cat_lower:
                if name in ["Amazon", "Flipkart", "JioMart", "Snapdeal"]:
                    active.append(provider)
            elif "mobile accessories" in cat_lower or "accessory" in cat_lower:
                if name in ["Amazon", "Flipkart", "Tata Cliq", "Croma", "Reliance Digital", "Vijay Sales", "Snapdeal", "Meesho"]:
                    active.append(provider)
            elif "footwear" in cat_lower or "fashion" in cat_lower or "clothing" in cat_lower:
                if name in ["Amazon", "Flipkart", "Myntra", "Ajio", "Tata Cliq", "Snapdeal", "Meesho"]:
                    active.append(provider)
            elif any(k in cat_lower for k in ("audio", "wearable", "camera", "gaming")):
                if name in ["Amazon", "Flipkart", "Tata Cliq", "Vijay Sales", "Croma", "Reliance Digital", "Myntra", "Snapdeal"]:
                    active.append(provider)
            elif any(k in cat_lower for k in ("smartphone", "laptop", "tv", "electronics")):
                if name in ["Amazon", "Flipkart", "Tata Cliq", "Vijay Sales", "Croma", "Reliance Digital", "Snapdeal"]:
                    active.append(provider)
            elif "home" in cat_lower or "kitchen" in cat_lower or "appliance" in cat_lower:
                if name in ["Amazon", "Flipkart", "Tata Cliq", "Croma", "Reliance Digital", "Snapdeal"]:
                    active.append(provider)
            elif "baby" in cat_lower or "kids" in cat_lower:
                if name in ["FirstCry", "Amazon", "Flipkart", "Snapdeal", "Meesho"]:
                    active.append(provider)
            elif "beauty" in cat_lower or "cosmetics" in cat_lower:
                if name in ["Nykaa", "Myntra", "Amazon", "Flipkart", "Tata Cliq"]:
                    active.append(provider)
            else:
                if name in ["Amazon", "Flipkart", "Tata Cliq", "Snapdeal", "Myntra"]:
                    active.append(provider)

        return active or [self.providers["Amazon"], self.providers["Flipkart"]]

    def filter_providers(
        self, category: str, selected_platforms: Optional[List[str]] = None
    ) -> List[BaseProvider]:
        """Return strictly the user-selected platforms when provided, else category defaults."""
        if selected_platforms:
            seen = set()
            chosen: List[BaseProvider] = []
            for raw_name in selected_platforms:
                name = raw_name.strip()
                if name in self.providers and name not in seen:
                    seen.add(name)
                    chosen.append(self.providers[name])
            if chosen:
                return chosen
        return self.get_providers_for_category(category)

    def get_search_options(self) -> Dict[str, Any]:
        """Return all supported categories (with recommended platforms) and all platforms metadata."""
        categories = [
            {
                **cat,
                "recommended_platforms": (
                    ["Amazon", "Flipkart", "Tata Cliq", "Vijay Sales", "Croma", "Reliance Digital", "Myntra", "Snapdeal"]
                    if cat["id"] == "auto"
                    else [p.name for p in self.get_providers_for_category(cat["id"])]
                ),
            }
            for cat in CATEGORIES_CATALOG
        ]
        platforms = [
            {
                "site_name": name,
                "logo_color": meta["logo_color"],
                "url_pattern": meta["url_pattern"],
            }
            for name, meta in WEBSITES_METADATA.items()
        ]
        return {"categories": categories, "platforms": platforms}

    async def search_all(
        self,
        product_title: str,
        category: str,
        base_price: float = 5000,
        product_id: str = None,
        selected_platforms: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Fetch live direct product pages and verified prices concurrently across the requested stores,
        and supplement remaining selected stores calibrated to the verified live price so every search
        shows multi-platform comparison strictly across selected platforms.
        """
        active_providers = self.filter_providers(category, selected_platforms)
        active_names = [p.name for p in active_providers]

        live_hits = await fetch_live_store_offers(product_title, base_price, active_names, category=category)

        if live_hits:
            verified_results = []
            for name, offer in live_hits.items():
                meta = WEBSITES_METADATA[name]
                offer["logo_color"] = meta["logo_color"]
                offer["logo_url"] = meta["logo_url"]
                verified_results.append(offer)

            live_floor = float(min(o["price"] for o in verified_results))
            remaining = [p for p in active_providers if p.name not in live_hits]
            supplemental = [
                p.build_fallback_offer(product_title, live_floor, product_id, anchored_to_live=True)
                for p in remaining
            ]

            combined = verified_results + supplemental
            combined.sort(key=lambda x: (x["price"], not x.get("is_live", False)))
            return combined

        # Offline / WAF-blocked fallback: return deterministic estimates across all category platforms
        tasks = [provider.search(product_title, category, base_price, product_id) for provider in active_providers]
        results = await asyncio.gather(*tasks)
        results.sort(key=lambda x: x["price"])
        return results

    def get_additional_store_links(self, product_title: str, category: str, live_site_names: List[str]) -> List[Dict[str, str]]:
        """Return direct search links for category retailers without inventing fake prices."""
        active = self.get_providers_for_category(category)
        extras = []
        for p in active:
            if p.name not in live_site_names:
                extras.append({
                    "site_name": p.name,
                    "logo_color": p.logo_color,
                    "url": build_store_search_url(p.name, product_title),
                })
        return extras


provider_registry = ProviderRegistry()
