"""Vendor onboarding completion endpoints."""
from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timezone
from typing import Dict, Any
from motor.motor_asyncio import AsyncIOMotorDatabase

from auth import require_role
from api.deps import get_db
from models import VendorOnboardingUpdate, UserRole
from services.vendor_onboarding import validate_onboarding
from services.vendor_type import resolve_vendor_type

router = APIRouter(prefix="/api/vendors", tags=["vendor-onboarding"])


@router.put("/{vendor_id}/onboarding")
async def update_vendor_onboarding(
    vendor_id: str,
    payload: VendorOnboardingUpdate,
    current_user: dict = Depends(require_role([UserRole.VENDOR, UserRole.ADMIN])),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    vendor_doc = await db.vendors.find_one({"id": vendor_id}, {"_id": 0})
    if not vendor_doc:
        raise HTTPException(status_code=404, detail="Vendor not found")

    is_owner = current_user.get("role") == UserRole.ADMIN or vendor_doc.get("user_id") == current_user.get("sub")
    if not is_owner:
        raise HTTPException(status_code=403, detail="Not authorized")

    update_data = payload.model_dump(exclude_unset=True)

    # Merge details
    details = vendor_doc.get("details", {})
    incoming_details = update_data.pop("details", None) or {}
    if isinstance(incoming_details, dict):
        details.update(incoming_details)

    # Keep structured fields inside details for assistant validations
    structured_keys = [
        "grocery_items",
        "dj_equipment",
        "dj_packages",
        "dj_crew_size",
        "caterer_menu_items",
        "caterer_price_per_plate",
        "decorator_themes",
        "decorator_inventory",
        "decorator_setup_types",
        "venue_types",
        "amenities",
        "pricing_options",
        "photo_gallery",
        "floor_plans",
        "virtual_tour_url",
        "makeup_specializations",
        "makeup_services",
        "before_after_gallery",
        "photo_services",
        "photo_packages",
        "equipment_details",
        "transport_vehicles",
        "rental_duration_options",
        "driver_included",
        "decoration_services",
        "mehandi_services",
        "mehandi_pricing",
    ]
    extra_keys = [
        "delivery_radius",
        "delivery_schedule",
        "minimum_order_quantity",
        "quality_grade",
        "cuisine_specializations",
        "dietary_options",
        "service_style",
        "tasting_availability",
        "performance_type",
        "genres",
        "availability_calendar",
        "cancellation_policy",
        "pricing_model",
    ]
    for key in structured_keys:
        if key in update_data:
            details[key] = update_data.get(key)
    for key in extra_keys:
        if key in update_data:
            details[key] = update_data.get(key)

    update_data["details"] = details

    onboarding = validate_onboarding({
        "category_id": vendor_doc.get("category_id"),
        "business_name": update_data.get("business_name", vendor_doc.get("business_name")),
        "owner_name": update_data.get("owner_name", vendor_doc.get("owner_name")),
        "city": update_data.get("city", vendor_doc.get("city")),
        "location": update_data.get("location", vendor_doc.get("location")),
        "details": details,
        "price_min": update_data.get("price_min", vendor_doc.get("price_min")),
        "price_max": update_data.get("price_max", vendor_doc.get("price_max")),
    })

    update_data.update({
        "onboarding_status": onboarding.get("status"),
        "onboarding_missing_required": onboarding.get("missing_required", []),
        "onboarding_missing_recommended": onboarding.get("missing_recommended", []),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    })

    await db.vendors.update_one({"id": vendor_id}, {"$set": update_data})
    updated = await db.vendors.find_one({"id": vendor_id}, {"_id": 0})

    return {
        "vendor": updated,
        "onboarding": onboarding,
    }
