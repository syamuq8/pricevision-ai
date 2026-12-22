"""Machine Learning & Deep Learning inference engines for PriceVision AI.

Includes:
1. Supervised Scikit-Learn Category Classifier (Word+Char TF-IDF + LogisticRegression)
2. Supervised Scikit-Learn Log-Price Estimator (TF-IDF + Ridge Regression)
3. Hybrid Semantic Product Matcher with Product-Type & Model-Number Guard
4. MobileNetV3-Large ONNX Vision CNN Classifier + Visual Feature Extractor
5. Bundled RapidOCR ONNX Text Extractor + RapidFuzz Brand Resolver
6. Live OpenGraph / JSON-LD / Slug URL Extractor
"""

import base64
import json
import math
import os
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, unquote_plus, urlparse

import numpy as np
import requests
from PIL import Image, ImageOps

from app.services.catalog_data import (
    CATEGORY_DEFAULT_IMAGES,
    IMAGENET_PRODUCT_MAP,
    KNOWN_BRANDS,
    ML_TRAINING_CORPUS,
    PRODUCT_CATALOG,
    PRODUCT_TYPE_PATTERNS,
)

try:
    from bs4 import BeautifulSoup
    HAS_BS4 = True
except Exception:
    HAS_BS4 = False

try:
    from rapidfuzz import fuzz
    HAS_RAPIDFUZZ = True
except Exception:
    HAS_RAPIDFUZZ = False

try:
    import onnxruntime as ort
    HAS_ORT = True
except Exception:
    HAS_ORT = False

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.metrics.pairwise import cosine_similarity
    from sklearn.pipeline import FeatureUnion, Pipeline
    HAS_SKLEARN = True
except Exception:
    HAS_SKLEARN = False

try:
    from rapidocr import RapidOCR
    HAS_RAPIDOCR = True
except Exception:
    HAS_RAPIDOCR = False


_ML_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ml")
_OCR_DIR = os.path.join(_ML_DIR, "ocr")

_STOPWORDS_GENERIC = {
    "the", "and", "with", "for", "pro", "max", "plus", "mini", "ultra",
    "new", "black", "white", "blue", "silver", "gold", "titanium", "standard",
    "edition", "wireless", "bluetooth", "5g", "4g", "smart", "digital",
    "men", "women", "mens", "womens", "unisex", "gen", "series",
}

_BOT_TITLE_MARKERS = (
    "robot check",
    "captcha",
    "access denied",
    "attention required",
    "just a moment",
    "something went wrong",
    "404",
    "not found",
    "page not found",
    "are you a human",
    "sorry!",
)

_GENERIC_SITE_TITLES = {
    "amazon", "amazon.in", "amazon.com", "flipkart", "flipkart.com", "myntra",
    "ajio", "meesho", "croma", "reliance digital", "reliancedigital", "tata cliq",
    "tatacliq", "vijay sales", "vijaysales", "snapdeal", "nykaa", "firstcry",
    "jiomart", "online shopping", "home", "welcome",
}


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-zA-Z0-9.+&'\-/\s]", " ", text or "")).strip()


def _extract_model_numbers(text: str) -> set:
    """Extract version/model tokens such as 13, 15, s23, s24, 1000xm5, m3, ps5."""
    cleaned = re.sub(r"\b\d+\.\d+\b", " ", (text or "").lower())
    cleaned = re.sub(
        r"\b\d+\s*(?:cm|mm|inch|inches|mah|hz|mp|fps|hrs|hr|gb|tb|mb|kg|gm|g|ml|watts?|w)\b",
        " ",
        cleaned,
    )
    raw_tokens = re.findall(r"[a-z0-9]+", cleaned)
    ignored = {
        "5g", "4g", "4k", "2k", "3d", "128gb", "256gb", "512gb", "1tb", "2tb",
        "4gb", "6gb", "8gb", "12gb", "16gb", "32gb", "64gb", "100g", "200g",
        "500g", "1kg", "30ml", "50ml", "100ml", "400ml", "1l", "5l",
    }
    return {
        t for t in raw_tokens
        if re.search(r"\d", t) and t not in ignored and len(t) <= 10
    }


class TextMLModels:
    """Scikit-Learn NLP pipeline for category classification, price estimation, and matching."""

    def __init__(self) -> None:
        self.category_pipeline: Optional[Any] = None
        self.price_pipeline: Optional[Any] = None
        self.catalog_vectorizer: Optional[Any] = None
        self.catalog_matrix: Optional[Any] = None
        self._trained = False

    def _ensure_trained(self) -> None:
        if self._trained or not HAS_SKLEARN:
            return

        texts: List[str] = []
        categories: List[str] = []
        log_prices: List[float] = []

        for p in PRODUCT_CATALOG:
            txt = f"{p['title']} {p['brand']} {p['category']} {p['specs']} {' '.join(p.get('keywords', []))}"
            texts.append(txt)
            categories.append(p["category"])
            log_prices.append(math.log1p(float(p["base_price"])))

        for title, cat, ptype, price in ML_TRAINING_CORPUS:
            texts.append(f"{title} {cat} {ptype}")
            categories.append(cat)
            log_prices.append(math.log1p(float(price)))

        # 1. Supervised Category Classifier
        cat_features = FeatureUnion([
            ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)),
        ])
        self.category_pipeline = Pipeline([
            ("features", cat_features),
            ("clf", LogisticRegression(C=5.0, max_iter=1000)),
        ])
        self.category_pipeline.fit(texts, categories)

        # 2. Supervised Log-Price Ridge Regressor
        price_features = FeatureUnion([
            ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)),
        ])
        self.price_pipeline = Pipeline([
            ("features", price_features),
            ("reg", Ridge(alpha=1.0)),
        ])
        self.price_pipeline.fit(texts, log_prices)

        # 3. Catalog Retrieval Index
        catalog_docs = [
            f"{p['title']} {p['brand']} {p['model_number']} {p['product_type']} {' '.join(p.get('keywords', []))} {p['specs']}"
            for p in PRODUCT_CATALOG
        ]
        self.catalog_vectorizer = FeatureUnion([
            ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)),
        ])
        self.catalog_matrix = self.catalog_vectorizer.fit_transform(catalog_docs)
        self._trained = True

    def extract_brand(self, text: str) -> str:
        """Identify known e-commerce brands by earliest position in text, with fuzzy typo tolerance."""
        if not text:
            return "Generic"
        text_lower = text.lower()
        matches: List[Tuple[int, int, str]] = []
        for brand in KNOWN_BRANDS:
            b_low = brand.lower()
            if b_low == "noise" and re.search(r"\bnoise\s+cancel", text_lower):
                continue
            m = re.search(r"\b" + re.escape(b_low) + r"\b", text_lower)
            if m:
                matches.append((m.start(), -len(brand), brand))

        if matches:
            matches.sort()
            return matches[0][2]

        if HAS_RAPIDFUZZ:
            words = re.findall(r"[a-zA-Z]{4,}", text)
            best_brand = None
            best_score = 0.0
            for w in words:
                w_low = w.lower()
                for brand in KNOWN_BRANDS:
                    if len(brand) < 5:
                        continue
                    b_low = brand.lower()
                    score = fuzz.ratio(w_low, b_low)
                    threshold = 75.0 if (len(w_low) >= 5 and len(b_low) >= 6 and w_low[0] == b_low[0]) else 82.0
                    if score >= threshold and score > best_score:
                        best_score = score
                        best_brand = brand
            if best_brand:
                return best_brand

        words = [w for w in re.findall(r"[a-zA-Z0-9]+", text) if len(w) >= 2]
        if words and not words[0].isdigit() and len(words[0]) <= 16:
            return words[0].title()
        return "Generic"

    def infer_product_type(self, text: str) -> Optional[str]:
        """Infer specific product type (smartwatch, smartphone, television, shoes, etc.)."""
        if not text:
            return None
        t = text.lower()
        if re.search(r"\bgalaxy\s+[samzf]\d+\b", t):
            return "smartphone"
        # Check more specific types before generic ones (smartwatch before watch, earbuds before headphones)
        ordered_types = [
            "mobile_accessory", "smartwatch", "watch", "tablet", "laptop", "smartphone", "earbuds",
            "headphones", "speaker", "television", "camera", "console", "mouse",
            "keyboard", "monitor", "shoes", "sunglasses", "backpack", "perfume",
            "skincare", "coffee", "vacuum", "supplement", "baby_care", "appliance",
        ]
        for ptype in ordered_types:
            patterns = PRODUCT_TYPE_PATTERNS.get(ptype, [])
            for pat in patterns:
                if re.search(r"\b" + re.escape(pat) + r"\b", t):
                    return ptype
        return None

    def predict_category(self, text: str) -> Tuple[str, float]:
        """Predict product category using trained LogisticRegression classifier."""
        self._ensure_trained()
        if not text or not text.strip():
            return ("Electronics", 0.5)

        if self.category_pipeline is not None:
            probs = self.category_pipeline.predict_proba([text])[0]
            classes = self.category_pipeline.classes_
            best_idx = int(np.argmax(probs))
            return (str(classes[best_idx]), float(probs[best_idx]))

        ptype = self.infer_product_type(text)
        fallback_map = {
            "mobile_accessory": "Electronics - Mobile Accessories",
            "smartphone": "Electronics - Smartphones",
            "laptop": "Electronics - Laptops",
            "tablet": "Electronics - Laptops",
            "headphones": "Electronics - Audio",
            "earbuds": "Electronics - Audio",
            "speaker": "Electronics - Audio",
            "smartwatch": "Electronics - Wearables",
            "watch": "Electronics - Wearables",
            "camera": "Electronics - Cameras & Gaming",
            "console": "Electronics - Cameras & Gaming",
            "television": "Electronics - TV & Appliances",
            "shoes": "Footwear",
            "sunglasses": "Fashion",
            "backpack": "Fashion",
            "skincare": "Beauty & Cosmetics",
            "perfume": "Beauty & Cosmetics",
            "coffee": "Groceries",
            "supplement": "Groceries",
            "baby_care": "Baby & Kids",
            "vacuum": "Home & Kitchen",
            "appliance": "Home & Kitchen",
        }
        return (fallback_map.get(ptype, "Electronics"), 0.6)

    def predict_price(self, text: str, category_hint: Optional[str] = None) -> float:
        """Estimate realistic INR price using trained Ridge Log-Price regressor."""
        self._ensure_trained()
        if not text or not text.strip():
            return 5000.0

        query_input = f"{text} {category_hint or ''}".strip()
        if self.price_pipeline is not None:
            log_pred = float(self.price_pipeline.predict([query_input])[0])
            raw_price = math.expm1(log_pred)
            # Clamp to sensible e-commerce bounds and round cleanly
            price = max(199.0, min(raw_price, 350000.0))
            if price >= 10000:
                return float(round(price, -2))
            if price >= 1000:
                return float(round(price, -1))
            return float(round(price))

        return 4999.0

    def match_catalog(self, query: str, category_hint: Optional[str] = None) -> List[Tuple[Dict[str, Any], float]]:
        """
        Match query against PRODUCT_CATALOG using hybrid ML similarity + strict
        brand / product-type / generation compatibility checks so unmatched
        products never hijack onto unrelated catalog entries.
        """
        if not query or not query.strip():
            return []

        self._ensure_trained()
        q_clean = _normalize_text(query)
        q_lower = q_clean.lower()
        q_type = self.infer_product_type(q_clean)
        q_brand = self.extract_brand(q_clean)
        q_brand_known = q_brand in KNOWN_BRANDS
        q_models = _extract_model_numbers(q_clean)
        hint_clean = (category_hint or "").strip().lower()
        if hint_clean in ("", "auto", "auto-detect", "all"):
            hint_clean = ""

        if self.catalog_vectorizer is not None and self.catalog_matrix is not None:
            q_vec = self.catalog_vectorizer.transform([q_clean])
            tfidf_sims = cosine_similarity(q_vec, self.catalog_matrix)[0]
        else:
            tfidf_sims = np.zeros(len(PRODUCT_CATALOG))

        q_tokens = {
            t for t in re.findall(r"[a-z0-9]+", q_lower)
            if len(t) > 1 and t not in _STOPWORDS_GENERIC
        }

        scored: List[Tuple[Dict[str, Any], float]] = []
        for idx, product in enumerate(PRODUCT_CATALOG):
            if hint_clean:
                p_cat_low = product["category"].lower()
                if hint_clean not in p_cat_low and p_cat_low not in hint_clean:
                    continue
            p_type = product.get("product_type")
            p_brand = product["brand"]
            p_models = _extract_model_numbers(f"{product['title']} {product['model_number']}")

            # Guard 1: Product-type mismatch (e.g. Apple Watch query vs iPhone / MacBook)
            if q_type and p_type and q_type != p_type:
                compatible_pairs = {("smartwatch", "watch"), ("watch", "smartwatch")}
                if (q_type, p_type) not in compatible_pairs:
                    continue

            # Guard 2: Explicit brand conflict (e.g. Nike Shoes vs Adidas Shoes)
            if q_brand_known and q_brand.lower() != p_brand.lower():
                # Allow Nothing/CMF umbrella
                if not ({q_brand.lower(), p_brand.lower()} <= {"nothing", "cmf"}):
                    continue

            # Guard 3: Explicit version/model conflict (e.g. iPhone 13 vs iPhone 15, s23 vs s24, xm4 vs xm5)
            q_nums = {m for m in q_models if m.isdigit() and 1 <= int(m) <= 99}
            p_nums = {m for m in p_models if m.isdigit() and 1 <= int(m) <= 99}
            if q_nums and p_nums and not q_nums.intersection(p_nums):
                if not any(re.search(r"\b" + re.escape(n) + r"\b", product["title"].lower()) for n in q_nums):
                    continue

            q_ver = {m for m in q_models if re.search(r"[a-z]+\d+|\d+[a-z]+", m)}
            p_ver = {m for m in p_models if re.search(r"[a-z]+\d+|\d+[a-z]+", m)}
            if q_ver and p_ver:
                p_alnum = set(re.findall(r"[a-z0-9]+", f"{product['title']} {product['model_number']}".lower()))
                has_ver_conflict = False
                for qv in q_ver:
                    if qv not in p_alnum:
                        qv_prefix = re.sub(r"\d+", "", qv)
                        if any(pv != qv and re.sub(r"\d+", "", pv) == qv_prefix for pv in p_ver):
                            has_ver_conflict = True
                            break
                if has_ver_conflict:
                    continue

            score = float(tfidf_sims[idx])

            if HAS_RAPIDFUZZ:
                fuzz_score = fuzz.token_set_ratio(q_lower, product["title"].lower()) / 100.0
                score = 0.55 * score + 0.45 * fuzz_score

            # Exact model number bonus
            clean_q = re.sub(r"[^a-z0-9]", "", q_lower)
            clean_model = re.sub(r"[^a-z0-9]", "", product["model_number"].lower())
            if clean_model and len(clean_model) >= 3 and clean_model in clean_q:
                score += 0.35

            # Non-stopword distinctive token overlap
            p_tokens = {
                t for t in re.findall(r"[a-z0-9]+", f"{product['title']} {' '.join(product.get('keywords', []))}".lower())
                if len(t) > 1 and t not in _STOPWORDS_GENERIC
            }
            meaningful_overlap = q_tokens.intersection(p_tokens)
            if not meaningful_overlap and score < 0.55:
                continue

            # Require strong semantic confidence so generic unmatched items stay unmatched
            if score >= 0.44:
                scored.append((product, min(score, 0.99)))

        scored.sort(key=lambda x: x[1], reverse=True)
        return scored


class VisionONNXEngine:
    """Zero-Shot CLIP ViT-B-32 ONNX Vision Classifier & Visual Embedding Engine."""

    def __init__(self) -> None:
        self.session: Optional[Any] = None
        self.concept_embeddings: Optional[np.ndarray] = None
        self.concepts: List[Dict[str, Any]] = []
        self._load_attempted = False

    def _ensure_loaded(self) -> bool:
        if self._load_attempted:
            return self.session is not None
        self._load_attempted = True

        model_path = os.path.join(_ML_DIR, "clip_vision_int8.onnx")
        npz_path = os.path.join(_ML_DIR, "clip_concepts.npz")
        meta_path = os.path.join(_ML_DIR, "clip_concepts.json")
        if not HAS_ORT or not os.path.exists(model_path) or not os.path.exists(npz_path) or not os.path.exists(meta_path):
            return False

        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                self.concepts = json.load(f)
            data = np.load(npz_path)
            self.concept_embeddings = data["embeddings"].astype(np.float32)
            self.session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
            return True
        except Exception as e:
            print(f"VisionONNXEngine CLIP load failed: {e}")
            self.session = None
            return False

    @staticmethod
    def _preprocess_clip(pil_img: Image.Image) -> np.ndarray:
        arr = np.asarray(pil_img, dtype=np.float32) / 255.0
        mean = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
        std = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)
        return np.transpose((arr - mean) / std, (2, 0, 1))

    def classify_image(self, image_path: str) -> Optional[Dict[str, Any]]:
        """Run CLIP ViT-B-32 ONNX zero-shot inference and match against commercial concepts."""
        if not self._ensure_loaded():
            return None

        try:
            with Image.open(image_path) as img:
                rgb = img.convert("RGB")
                view_pad = ImageOps.pad(rgb, (224, 224), color=(248, 248, 248))
                view_fit = rgb.resize((224, 224))
                batch = np.stack(
                    [self._preprocess_clip(view_pad), self._preprocess_clip(view_fit)],
                    axis=0,
                )

            v_embs = self.session.run(None, {"pixel_values": batch})[0]
            v_embs = v_embs / np.linalg.norm(v_embs, axis=-1, keepdims=True)
            avg_emb = np.mean(v_embs, axis=0)
            avg_emb = avg_emb / np.linalg.norm(avg_emb)

            sims = (self.concept_embeddings @ avg_emb).astype(np.float32)
            # Softmax with CLIP temperature scale for confidence scoring
            scaled = np.exp((sims - np.max(sims)) * 28.0)
            probs = scaled / np.sum(scaled)

            top_indices = np.argsort(-sims)[:6]
            top_predictions = [
                {
                    "label": self.concepts[int(i)]["name"],
                    "category": self.concepts[int(i)]["category"],
                    "catalog_id": self.concepts[int(i)].get("catalog_id"),
                    "sim": float(sims[int(i)]),
                    "prob": float(probs[int(i)]),
                }
                for i in top_indices
            ]

            best = top_predictions[0]
            second = top_predictions[1] if len(top_predictions) > 1 else None

            # If two specific branded items of the same category tie closely (within 0.012 sim),
            # prefer any unbranded generic concept in top-3 so we don't over-commit to the wrong brand.
            chosen = best
            if (
                second
                and best.get("catalog_id")
                and second.get("catalog_id")
                and best["category"] == second["category"]
                and (best["sim"] - second["sim"]) < 0.012
            ):
                generic_alt = next(
                    (p for p in top_predictions[:4] if not p.get("catalog_id") and p["category"] == best["category"]),
                    None,
                )
                if generic_alt:
                    chosen = generic_alt

            conf = min(0.96, max(0.68, 0.55 + chosen["sim"]))

            return {
                "top_predictions": top_predictions[:5],
                "mapped_name": chosen["label"],
                "mapped_category": chosen["category"],
                "catalog_id": chosen.get("catalog_id"),
                "raw_label": chosen["label"],
                "confidence": conf,
                "embedding": avg_emb,
            }
        except Exception as e:
            print(f"VisionONNXEngine CLIP inference error: {e}")
            return None


class OCRONNXEngine:
    """Bundled RapidOCR ONNX text extraction engine (read-only safe on Vercel)."""

    def __init__(self) -> None:
        self.engine: Optional[Any] = None
        self._init_attempted = False

    def _ensure_loaded(self) -> bool:
        if self._init_attempted:
            return self.engine is not None
        self._init_attempted = True

        if not HAS_RAPIDOCR:
            return False

        det_path = os.path.join(_OCR_DIR, "PP-OCRv6_det_small.onnx")
        cls_path = os.path.join(_OCR_DIR, "ch_ppocr_mobile_v2.0_cls_mobile.onnx")
        rec_path = os.path.join(_OCR_DIR, "PP-OCRv6_rec_small.onnx")

        try:
            if all(os.path.exists(p) for p in (det_path, cls_path, rec_path)):
                self.engine = RapidOCR(params={
                    "Global.log_level": "error",
                    "Det.model_path": det_path,
                    "Cls.model_path": cls_path,
                    "Rec.model_path": rec_path,
                })
            else:
                import tempfile
                self.engine = RapidOCR(params={
                    "Global.log_level": "error",
                    "Global.model_root_dir": os.path.join(tempfile.gettempdir(), "rapidocr_models"),
                })
            return True
        except Exception as e:
            print(f"OCRONNXEngine load failed: {e}")
            self.engine = None
            return False

    def extract_text(self, image_path: str) -> str:
        """Extract clean OCR text from an image (checks rotated crops if text is sparse)."""
        if not self._ensure_loaded():
            return ""

        try:
            result = self.engine(image_path)
            texts = list(result.txts) if getattr(result, "txts", None) else []

            # If fewer than 2 meaningful words detected, test 90-deg counter-clockwise rotation
            # to catch vertical logos on phones/bottles
            alpha_tokens = [t for t in texts if re.search(r"[a-zA-Z]{3,}", t)]
            if len(alpha_tokens) < 2:
                with Image.open(image_path) as img:
                    rot = np.array(img.convert("RGB").rotate(90, expand=True))
                rot_res = self.engine(rot)
                if getattr(rot_res, "txts", None):
                    for t in rot_res.txts:
                        if t not in texts:
                            texts.append(t)

            return " ".join(str(t).strip() for t in texts if str(t).strip())
        except Exception as e:
            print(f"OCRONNXEngine inference error: {e}")
            return ""


class URLScraperEngine:
    """Extracts product metadata from e-commerce URLs via HTTP OpenGraph/JSON-LD + Slug ML."""

    @staticmethod
    def _clean_slug_title(url: str) -> str:
        try:
            parsed = urlparse(url)
            qs = parse_qs(parsed.query)
            for key in ("q", "k", "query", "keywords", "field-keywords", "text"):
                if key in qs and qs[key]:
                    candidate = unquote_plus(qs[key][0]).strip()
                    if len(candidate) >= 3:
                        return candidate.title()

            parts = [unquote_plus(p) for p in parsed.path.split("/") if p]
            # Ignore pure store route parts
            ignored_parts = {"dp", "gp", "product", "products", "p", "item", "buy", "s", "search", "ref"}
            candidates = []
            for part in parts:
                low = part.lower()
                if low in ignored_parts or low.startswith("itm") or re.fullmatch(r"b0[a-z0-9]{8}", low) or low.isdigit():
                    continue
                if "-" in part or "_" in part or len(part) >= 6:
                    candidates.append(part)

            slug = max(candidates, key=len) if candidates else (max(parts, key=len) if parts else "")
            if slug:
                clean = slug.replace("-", " ").replace("_", " ")
                clean = re.sub(r"\b(dp|p|itm[a-f0-9]+|mp\d+|buy)\b", "", clean, flags=re.IGNORECASE)
                clean = " ".join(clean.split())
                if len(clean) >= 3:
                    return clean.title()
        except Exception as e:
            print(f"URL slug parsing failed: {e}")
        return ""

    @staticmethod
    def extract(url: str) -> Dict[str, Any]:
        slug_title = URLScraperEngine._clean_slug_title(url)
        scraped_title = ""
        scraped_image = None
        scraped_price = None

        if HAS_BS4:
            try:
                headers = {
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
                    ),
                    "Accept-Language": "en-IN,en;q=0.9",
                }
                resp = requests.get(url, headers=headers, timeout=3.5, allow_redirects=True)
                if resp.status_code == 200 and "text/html" in resp.headers.get("content-type", ""):
                    soup = BeautifulSoup(resp.text[:250000], "html.parser")

                    # 1. Check JSON-LD Product schema
                    for script in soup.find_all("script", type="application/ld+json"):
                        try:
                            data = json.loads(script.string or "")
                            items = data if isinstance(data, list) else [data]
                            for item in items:
                                if isinstance(item, dict) and item.get("@type") == "Product":
                                    if item.get("name"):
                                        scraped_title = str(item["name"]).strip()
                                    if item.get("image"):
                                        img_val = item["image"]
                                        scraped_image = img_val[0] if isinstance(img_val, list) else str(img_val)
                                    offers = item.get("offers")
                                    if isinstance(offers, dict) and offers.get("price"):
                                        scraped_price = float(offers["price"])
                                    break
                        except Exception:
                            pass

                    # 2. Check OpenGraph metadata
                    if not scraped_title:
                        og_title = soup.find("meta", property="og:title")
                        if og_title and og_title.get("content"):
                            scraped_title = og_title["content"].strip()
                    if not scraped_image:
                        og_img = soup.find("meta", property="og:image")
                        if og_img and og_img.get("content"):
                            scraped_image = og_img["content"].strip()

                    # 3. Fallback to <title>
                    if not scraped_title and soup.title and soup.title.string:
                        scraped_title = soup.title.string.strip()

                    if scraped_title:
                        # Clean common retailer suffixes
                        scraped_title = re.sub(
                            r"\s*[-|:]\s*(Buy Online|Amazon\.in|Flipkart\.com|Myntra|Ajio|Croma|Reliance Digital).*$",
                            "",
                            scraped_title,
                            flags=re.IGNORECASE,
                        ).strip()
                        low = scraped_title.lower()
                        host = urlparse(url).netloc.replace("www.", "").lower()
                        if (
                            any(marker in low for marker in _BOT_TITLE_MARKERS)
                            or low in _GENERIC_SITE_TITLES
                            or low == host
                            or (slug_title and len(scraped_title.split()) < 2)
                        ):
                            scraped_title = ""
            except Exception:
                pass

        # Prefer scraped title if clean and informative, else slug title
        final_title = scraped_title if len(scraped_title) >= 5 else slug_title
        if not final_title:
            host = urlparse(url).netloc.replace("www.", "")
            final_title = f"Product from {host}" if host else "Searched Product"

        return {
            "title": final_title[:140],
            "image_url": scraped_image,
            "scraped_price": scraped_price,
            "source_method": "Live Web Metadata + ML" if scraped_title else "URL Slug Parser + ML",
        }


def try_gemini_vision_identify(image_path: str) -> Optional[Dict[str, str]]:
    """Optional Gemini / Vercel AI Gateway multimodal vision identification when API key exists."""
    gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    gateway_key = os.getenv("AI_GATEWAY_API_KEY")
    if not gemini_key and not gateway_key:
        return None

    try:
        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")
        ext = os.path.splitext(image_path)[1].lower().lstrip(".")
        mime = f"image/{'jpeg' if ext in ('jpg', 'jpeg', '') else ext}"
        prompt = (
            "Identify the exact commercial product in this image for e-commerce price comparison. "
            "Reply ONLY with valid JSON: {\"product_name\": \"...\", \"brand\": \"...\", \"category\": \"...\"}"
        )

        if gemini_key:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}"
            payload = {
                "contents": [{
                    "parts": [
                        {"text": prompt},
                        {"inline_data": {"mime_type": mime, "data": b64}},
                    ]
                }]
            }
            resp = requests.post(url, json=payload, timeout=7)
            if resp.status_code == 200:
                txt = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                match = re.search(r"\{.*\}", txt, re.DOTALL)
                if match:
                    return json.loads(match.group(0))
        elif gateway_key:
            resp = requests.post(
                "https://ai-gateway.vercel.sh/v1/chat/completions",
                headers={"Authorization": f"Bearer {gateway_key}", "Content-Type": "application/json"},
                json={
                    "model": "google/gemini-2.5-flash",
                    "messages": [{
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                        ],
                    }],
                },
                timeout=7,
            )
            if resp.status_code == 200:
                txt = resp.json()["choices"][0]["message"]["content"]
                match = re.search(r"\{.*\}", txt, re.DOTALL)
                if match:
                    return json.loads(match.group(0))
    except Exception as e:
        print(f"Optional Gemini Vision fallback skipped: {e}")
    return None


text_ml = TextMLModels()
vision_onnx = VisionONNXEngine()
ocr_onnx = OCRONNXEngine()
