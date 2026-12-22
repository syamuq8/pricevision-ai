import datetime
import json
import os
import random
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel

from app import database
from app.config import settings
from app.routes.auth import get_current_user_optional
from app.services.ai_service import AIService
from app.services.provider_service import provider_registry

router = APIRouter(prefix="/products", tags=["products"])


class UrlSearchRequest(BaseModel):
    url: str
    category: Optional[str] = None
    platforms: Optional[List[str]] = None


class TextSearchRequest(BaseModel):
    query: str
    category: Optional[str] = None
    platforms: Optional[List[str]] = None


def _parse_platforms_form(raw_platforms: Optional[str]) -> Optional[List[str]]:
    if not raw_platforms or not raw_platforms.strip():
        return None
    text = raw_platforms.strip()
    if text.startswith("["):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                cleaned = [str(p).strip() for p in parsed if str(p).strip()]
                return cleaned or None
        except Exception:
            pass
    cleaned = [p.strip() for p in text.split(",") if p.strip()]
    return cleaned or None


@router.get("/options")
async def get_search_options():
    """Return available categories (including Mobile Accessories) and supported comparison platforms."""
    return provider_registry.get_search_options()


async def _record_and_seed_history(product_id: str, results: List[Dict[str, Any]]) -> None:
    """Record current offer prices and ensure baseline 30-day history points exist."""
    for r in results:
        await database.record_price(
            site_name=r["site_name"],
            product_key=product_id,
            price=r["price"],
        )
        history = await database.get_price_history(r["site_name"], product_id)
        if len(history) < 3:
            conn = database.get_sqlite_conn() if database.use_sqlite else None
            try:
                for days_ago in (30, 20, 10):
                    historical_date = (datetime.datetime.now() - datetime.timedelta(days=days_ago)).isoformat()
                    seed_price = int(r["price"] * random.uniform(0.95, 1.15))
                    if conn:
                        conn.execute(
                            "INSERT INTO price_history (id, site_name, product_key, price, created_at) VALUES (?, ?, ?, ?, ?)",
                            (str(uuid.uuid4()), r["site_name"], product_id, seed_price, historical_date),
                        )
                    else:
                        await database.mongo_db.price_history.insert_one({
                            "_id": str(uuid.uuid4()),
                            "site_name": r["site_name"],
                            "product_key": product_id,
                            "price": seed_price,
                            "created_at": historical_date,
                        })
                if conn:
                    conn.commit()
            finally:
                if conn:
                    conn.close()


async def _run_comparison_pipeline(
    product_details: Dict[str, Any],
    query_type: str,
    query_val: str,
    current_user: Optional[Dict],
    selected_platforms: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Execute multi-store search, seed price history, generate AI tips, and persist search log."""
    product_id = product_details["product_id"]
    base_price = float(product_details.get("base_price") or AIService.estimate_price(
        product_details["product_name"], product_details["category"]
    ))
    catalog_id = product_id if product_details.get("is_catalog_match") else None

    results = await provider_registry.search_all(
        product_title=product_details["product_name"],
        category=product_details["category"],
        base_price=base_price,
        product_id=catalog_id,
        selected_platforms=selected_platforms,
    )
    shown_names = [r["site_name"] for r in results]
    additional_stores = (
        []
        if selected_platforms
        else provider_registry.get_additional_store_links(
            product_details["product_name"],
            product_details["category"],
            shown_names,
        )
    )

    await _record_and_seed_history(product_id, results)
    ai_recommendations = AIService.generate_recommendations(results)

    user_id = current_user["id"] if current_user else None
    await database.save_search_record(
        user_id=user_id,
        query_type=query_type,
        query_val=query_val,
        results=results,
    )

    return {
        "product_details": product_details,
        "results": results,
        "additional_stores": additional_stores,
        "selected_platforms": shown_names,
        "recommendations": ai_recommendations,
    }


@router.post("/search/image")
async def search_by_image(
    file: UploadFile = File(...),
    query: Optional[str] = Form(None),
    category: Optional[str] = Form(None),
    platforms: Optional[str] = Form(None),
    current_user: Optional[Dict] = Depends(get_current_user_optional),
):
    safe_name = file.filename or "upload.jpg"
    file_ext = os.path.splitext(safe_name)[1] or ".jpg"
    filename = f"{uuid.uuid4()}{file_ext}"
    file_path = os.path.join(settings.UPLOAD_DIR, filename)

    try:
        with open(file_path, "wb") as buffer:
            buffer.write(await file.read())
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save uploaded image: {e}",
        )

    try:
        ai_details = AIService.analyze_image(
            file_path,
            original_filename=safe_name,
            override_query=query,
            category_hint=category,
        )
    finally:
        # Clean up ephemeral upload files in serverless environments
        if os.getenv("VERCEL") and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass

    history_label = query.strip() if (query and query.strip()) else ai_details["product_name"]
    return await _run_comparison_pipeline(
        product_details=ai_details,
        query_type="image",
        query_val=history_label,
        current_user=current_user,
        selected_platforms=_parse_platforms_form(platforms),
    )


@router.post("/search/url")
async def search_by_url(
    req: UrlSearchRequest,
    current_user: Optional[Dict] = Depends(get_current_user_optional),
):
    url_clean = req.url.strip()
    if not (url_clean.startswith("http://") or url_clean.startswith("https://")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid URL format. Must start with http:// or https://",
        )

    extracted = AIService.extract_url_details(url_clean, category_hint=req.category)
    return await _run_comparison_pipeline(
        product_details=extracted,
        query_type="url",
        query_val=url_clean,
        current_user=current_user,
        selected_platforms=req.platforms,
    )


@router.post("/search/text")
async def search_by_text(
    req: TextSearchRequest,
    current_user: Optional[Dict] = Depends(get_current_user_optional),
):
    clean_query = req.query.strip()
    if not clean_query:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Search query cannot be empty",
        )

    product_details = AIService.build_product_profile(clean_query, category_hint=req.category)
    return await _run_comparison_pipeline(
        product_details=product_details,
        query_type="text",
        query_val=clean_query,
        current_user=current_user,
        selected_platforms=req.platforms,
    )


@router.get("/{product_id}/similar")
async def get_similar_products(
    product_id: str,
    category: Optional[str] = Query(None),
):
    return AIService.recommend_similar_products(product_id, category_hint=category)


@router.get("/{product_id}/price-history")
async def get_price_history_chart(product_id: str):
    conn = database.get_sqlite_conn() if database.use_sqlite else None
    history_points = []

    if conn:
        rows = conn.execute(
            """SELECT site_name, price, created_at FROM price_history
               WHERE product_key = ? ORDER BY created_at ASC""",
            (product_id,),
        ).fetchall()
        conn.close()
        for r in rows:
            history_points.append(dict(r))
    else:
        cursor = database.mongo_db.price_history.find({"product_key": product_id}).sort("created_at", 1)
        async for doc in cursor:
            history_points.append({
                "site_name": doc["site_name"],
                "price": doc["price"],
                "created_at": doc["created_at"],
            })

    grouped: Dict[str, Dict[str, Any]] = {}
    for pt in history_points:
        date_str = pt["created_at"][:10]
        if date_str not in grouped:
            grouped[date_str] = {"date": date_str}
        grouped[date_str][pt["site_name"]] = pt["price"]

    return sorted(grouped.values(), key=lambda x: x["date"])
