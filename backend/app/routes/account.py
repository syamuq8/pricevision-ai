from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status

from app import database
from app.models.schemas import OrderCreate, OrderStatusUpdate, UserResponse, VisitedItemCreate
from app.routes.auth import get_current_user

router = APIRouter(prefix="/account", tags=["account"])


@router.get("/dashboard")
async def get_account_dashboard(current_user: Dict[str, Any] = Depends(get_current_user)):
    """Return all logged-in user info: profile, visited products, search history, orders, and wishlist."""
    uid = current_user["id"]
    visited = await database.get_visited_items(uid)
    history = await database.get_search_records(uid)
    orders = await database.get_user_orders(uid)
    wishlist = await database.get_wishlist(uid)

    return {
        "user": UserResponse(**current_user),
        "visited": visited,
        "history": history,
        "orders": orders,
        "wishlist": wishlist,
        "stats": {
            "visited_count": len(visited),
            "history_count": len(history),
            "orders_count": len(orders),
            "wishlist_count": len(wishlist),
        },
    }


@router.get("/visited")
async def list_visited(current_user: Dict[str, Any] = Depends(get_current_user)):
    return await database.get_visited_items(current_user["id"])


@router.post("/visited")
async def add_visited_item(
    item: VisitedItemCreate,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    return await database.record_visit(current_user["id"], item.model_dump())


@router.delete("/visited/{visit_id}")
async def remove_visited_item(
    visit_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    ok = await database.delete_visited_item(current_user["id"], visit_id)
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visited item not found",
        )
    return {"message": "Visited item removed"}


@router.get("/orders")
async def list_orders(current_user: Dict[str, Any] = Depends(get_current_user)):
    return await database.get_user_orders(current_user["id"])


@router.post("/orders")
async def place_or_log_order(
    order: OrderCreate,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    created = await database.create_order(current_user["id"], order.model_dump())
    await database.add_notification(
        user_id=current_user["id"],
        n_type="order_placed",
        message=f"Order {created['order_number']} saved for {order.title[:35]} ({order.site_name}).",
    )
    return created


@router.patch("/orders/{order_id}")
async def patch_order_status(
    order_id: str,
    body: OrderStatusUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    ok = await database.update_order_status(current_user["id"], order_id, body.status)
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )
    return {"message": "Order status updated", "status": body.status}
