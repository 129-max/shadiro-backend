"""Grocery commerce endpoints for PRODUCT_VENDORs."""
from fastapi import APIRouter, HTTPException, Depends, Body, Query
from typing import List, Optional
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorDatabase

from models import (
    GroceryCatalogItem,
    GroceryOrder,
    GroceryOrderCreate,
    GroceryOrderStatus,
    UserRole,
    VendorType,
)
from auth import get_current_user, require_role
from api.deps import get_db
from modules.grocery import GroceryRepository, GroceryService
from services.vendor_type import resolve_vendor_type

router = APIRouter(prefix="/api/grocery", tags=["grocery"])


def get_grocery_service(db: AsyncIOMotorDatabase = Depends(get_db)) -> GroceryService:
    return GroceryService(GroceryRepository(db))


@router.get("/vendors/{vendor_id}/items")
async def list_vendor_items(
    vendor_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    items = await db.grocery_items.find({"vendor_id": vendor_id}, {"_id": 0}).to_list(200)
    if items:
        return {"items": items}
    # Fallback to legacy vendor.grocery_items for compatibility
    vendor = await db.vendors.find_one({"id": vendor_id}, {"_id": 0, "grocery_items": 1})
    legacy_items = vendor.get("grocery_items", []) if vendor else []
    normalized = []
    for item in legacy_items:
        normalized.append({
            "id": item.get("id"),
            "vendor_id": vendor_id,
            "name": item.get("name"),
            "category": item.get("category"),
            "unit": item.get("unit", "kg"),
            "unit_price": item.get("unit_price", 0),
            "stock_qty": 0,
            "is_available": item.get("availability", "in_stock") != "out_of_stock",
            "image_url": item.get("image_url"),
        })
    return {"items": normalized}


@router.post("/vendor/items", response_model=dict)
async def add_grocery_item(
    item: GroceryCatalogItem,
    current_user: dict = Depends(require_role([UserRole.VENDOR])),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    user_id = current_user.get("sub")
    vendor = await db.vendors.find_one({"user_id": user_id}, {"_id": 0, "id": 1, "category_id": 1, "vendor_type": 1})
    if not vendor:
        raise HTTPException(status_code=403, detail="Vendor profile not found")
    if resolve_vendor_type(vendor.get("category_id"), vendor.get("vendor_type")) != VendorType.PRODUCT_VENDOR:
        raise HTTPException(status_code=400, detail="Only grocery vendors can manage grocery items")
    if item.vendor_id != vendor.get("id"):
        raise HTTPException(status_code=403, detail="Cannot add items for another vendor")

    item_doc = item.model_dump()
    item_doc["created_at"] = item_doc["created_at"].isoformat()
    await db.grocery_items.insert_one(item_doc)
    return {"status": "success", "item_id": item_doc["id"]}


@router.put("/vendor/items/{item_id}")
async def update_grocery_item(
    item_id: str,
    update_data: dict = Body(...),
    current_user: dict = Depends(require_role([UserRole.VENDOR])),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    user_id = current_user.get("sub")
    vendor = await db.vendors.find_one({"user_id": user_id}, {"_id": 0, "id": 1, "category_id": 1, "vendor_type": 1})
    if not vendor:
        raise HTTPException(status_code=403, detail="Vendor profile not found")
    if resolve_vendor_type(vendor.get("category_id"), vendor.get("vendor_type")) != VendorType.PRODUCT_VENDOR:
        raise HTTPException(status_code=400, detail="Only grocery vendors can manage grocery items")

    update_payload = {k: v for k, v in update_data.items() if k in {"name", "category", "unit", "unit_price", "stock_qty", "is_available", "image_url"}}
    if not update_payload:
        raise HTTPException(status_code=400, detail="No valid fields to update")
    update_payload["updated_at"] = datetime.now(timezone.utc).isoformat()

    result = await db.grocery_items.find_one_and_update(
        {"id": item_id, "vendor_id": vendor.get("id")},
        {"$set": update_payload},
        return_document=True,
        projection={"_id": 0},
    )
    if not result:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"status": "success"}


@router.delete("/vendor/items/{item_id}")
async def delete_grocery_item(
    item_id: str,
    current_user: dict = Depends(require_role([UserRole.VENDOR])),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    user_id = current_user.get("sub")
    vendor = await db.vendors.find_one({"user_id": user_id}, {"_id": 0, "id": 1, "category_id": 1, "vendor_type": 1})
    if not vendor:
        raise HTTPException(status_code=403, detail="Vendor profile not found")
    if resolve_vendor_type(vendor.get("category_id"), vendor.get("vendor_type")) != VendorType.PRODUCT_VENDOR:
        raise HTTPException(status_code=400, detail="Only grocery vendors can manage grocery items")

    result = await db.grocery_items.delete_one({"id": item_id, "vendor_id": vendor.get("id")})
    if not result or result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"status": "success"}


@router.post("/orders", response_model=GroceryOrder)
async def create_grocery_order(
    payload: GroceryOrderCreate,
    current_user: dict = Depends(get_current_user),
    service: GroceryService = Depends(get_grocery_service),
):
    return await service.create_order_with_stock_transaction(payload=payload, current_user=current_user)


@router.get("/orders", response_model=List[GroceryOrder])
async def list_grocery_orders(
    status: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    role = current_user.get("role")
    query = {}
    if status:
        query["status"] = status

    if role == UserRole.USER:
        query["user_id"] = current_user.get("sub")
    elif role == UserRole.VENDOR:
        vendor = await db.vendors.find_one({"user_id": current_user.get("sub")}, {"_id": 0, "id": 1, "category_id": 1, "vendor_type": 1})
        if not vendor:
            return []
        if resolve_vendor_type(vendor.get("category_id"), vendor.get("vendor_type")) != VendorType.PRODUCT_VENDOR:
            return []
        query["vendor_id"] = vendor.get("id")

    orders = await db.grocery_orders.find(query, {"_id": 0}).sort("created_at", -1).to_list(200)
    return [GroceryOrder(**o) for o in orders]


@router.get("/orders/{order_id}", response_model=GroceryOrder)
async def get_grocery_order(
    order_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    order = await db.grocery_orders.find_one({"id": order_id}, {"_id": 0})
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    role = current_user.get("role")
    if role == UserRole.USER and order.get("user_id") != current_user.get("sub"):
        raise HTTPException(status_code=403, detail="Not allowed")
    if role == UserRole.VENDOR:
        vendor = await db.vendors.find_one({"user_id": current_user.get("sub")}, {"_id": 0, "id": 1})
        if not vendor or order.get("vendor_id") != vendor.get("id"):
            raise HTTPException(status_code=403, detail="Not allowed")

    return GroceryOrder(**order)


@router.put("/orders/{order_id}/status")
async def update_grocery_order_status(
    order_id: str,
    new_status: GroceryOrderStatus = Body(...),
    current_user: dict = Depends(get_current_user),
    service: GroceryService = Depends(get_grocery_service),
):
    return await service.update_order_status_with_transaction(
        order_id=order_id,
        new_status=new_status,
        current_user=current_user,
    )
