"""Vendor registration and onboarding router."""
from fastapi import APIRouter, HTTPException, Depends
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorDatabase

from models import VendorRegistration, VendorStatus, User, UserRole
from services.vendor_onboarding import validate_onboarding
from services.vendor_type import resolve_vendor_type
from auth import get_password_hash, create_access_token
from api.deps import get_db

router = APIRouter(prefix="/api", tags=["vendor-registration"])


@router.post("/vendor-register", response_model=dict)
async def vendor_register(
    vendor_data: VendorRegistration,
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Dedicated vendor registration - creates user + vendor in PENDING status."""
    import uuid

    existing_user = await db.users.find_one({"email": vendor_data.email}, {"_id": 0})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    user_id = str(uuid.uuid4())
    hashed_password = get_password_hash(vendor_data.password)

    user_doc = {
        "id": user_id,
        "email": vendor_data.email,
        "name": vendor_data.owner_name,
        "phone": vendor_data.phone,
        "role": UserRole.VENDOR,
        "hashed_password": hashed_password,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "is_active": True,
    }
    await db.users.insert_one(user_doc)

    vendor_id = str(uuid.uuid4())
    base_price = vendor_data.price_min or vendor_data.price_max
    onboarding_fields = {
        "delivery_radius": vendor_data.delivery_radius,
        "delivery_schedule": vendor_data.delivery_schedule,
        "product_catalog": vendor_data.product_catalog,
        "minimum_order_quantity": vendor_data.minimum_order_quantity,
        "quality_grade": vendor_data.quality_grade,
        "venue_types": vendor_data.venue_types,
        "amenities": vendor_data.amenities,
        "capacity_min": vendor_data.capacity_min,
        "capacity_max": vendor_data.capacity_max,
        "pricing_model": vendor_data.pricing_model,
        "availability_calendar": vendor_data.availability_calendar,
        "cancellation_policy": vendor_data.cancellation_policy,
        "portfolio_urls": vendor_data.portfolio_urls,
        "services_offered": vendor_data.services_offered,
        "package_tiers": vendor_data.package_tiers,
        "team_size": vendor_data.team_size,
        "specializations": vendor_data.specializations,
        "service_menu": vendor_data.service_menu,
        "products_used": vendor_data.products_used,
        "travel_charges": vendor_data.travel_charges,
        "trial_availability": vendor_data.trial_availability,
        "packages": vendor_data.packages,
        "delivery_timeline": vendor_data.delivery_timeline,
        "raw_footage_policy": vendor_data.raw_footage_policy,
        "themes": vendor_data.themes,
        "rental_items": vendor_data.rental_items,
        "cuisine_specializations": vendor_data.cuisine_specializations,
        "menu_items": vendor_data.menu_items,
        "dietary_options": vendor_data.dietary_options,
        "service_style": vendor_data.service_style,
        "tasting_availability": vendor_data.tasting_availability,
        "food_safety_certifications": vendor_data.food_safety_certifications,
        "performance_type": vendor_data.performance_type,
        "genres": vendor_data.genres,
        "performance_packages": vendor_data.performance_packages,
        "equipment_included": vendor_data.equipment_included,
        "video_samples": vendor_data.video_samples,
        "fleet_details": vendor_data.fleet_details,
        "vehicle_categories": vendor_data.vehicle_categories,
        "pricing_structure": vendor_data.pricing_structure,
        "insurance_coverage": vendor_data.insurance_coverage,
        "design_styles": vendor_data.design_styles,
        "quality_type": vendor_data.quality_type,
        "application_time_estimates": vendor_data.application_time_estimates,
        "home_service": vendor_data.home_service,
    }
    structured_fields = {
        "grocery_items": vendor_data.grocery_items,
        "dj_equipment": vendor_data.dj_equipment,
        "dj_packages": vendor_data.dj_packages,
        "dj_crew_size": vendor_data.dj_crew_size,
        "caterer_menu_items": vendor_data.caterer_menu_items,
        "caterer_price_per_plate": vendor_data.caterer_price_per_plate,
        "decorator_themes": vendor_data.decorator_themes,
        "decorator_inventory": vendor_data.decorator_inventory,
        "decorator_setup_types": vendor_data.decorator_setup_types,
        "venue_types": vendor_data.venue_types,
        "amenities": vendor_data.amenities,
        "pricing_options": vendor_data.pricing_options,
        "photo_gallery": vendor_data.photo_gallery,
        "floor_plans": vendor_data.floor_plans,
        "virtual_tour_url": vendor_data.virtual_tour_url,
        "makeup_specializations": vendor_data.makeup_specializations,
        "makeup_services": vendor_data.makeup_services,
        "before_after_gallery": vendor_data.before_after_gallery,
        "photo_services": vendor_data.photo_services,
        "photo_packages": vendor_data.photo_packages,
        "equipment_details": vendor_data.equipment_details,
        "transport_vehicles": vendor_data.transport_vehicles,
        "rental_duration_options": vendor_data.rental_duration_options,
        "driver_included": vendor_data.driver_included,
        "decoration_services": vendor_data.decoration_services,
        "mehandi_services": vendor_data.mehandi_services,
        "mehandi_pricing": vendor_data.mehandi_pricing,
    }
    details = {k: v for k, v in onboarding_fields.items() if v is not None}
    details.update({k: v for k, v in structured_fields.items() if v is not None})
    if vendor_data.details:
        details.update(vendor_data.details)
    onboarding = validate_onboarding({
        "category_id": vendor_data.category_id,
        "business_name": vendor_data.business_name,
        "owner_name": vendor_data.owner_name,
        "city": vendor_data.city,
        "details": details,
    })
    vendor_doc = {
        "id": vendor_id,
        "user_id": user_id,
        "business_name": vendor_data.business_name,
        "owner_name": vendor_data.owner_name,
        "category_id": vendor_data.category_id,
        "city": vendor_data.city,
        "location": vendor_data.city,
        "description": vendor_data.description,
        "service_areas": vendor_data.service_areas or [],
        "years_of_experience": vendor_data.years_of_experience,
        "price_min": vendor_data.price_min,
        "price_max": vendor_data.price_max,
        "base_price": base_price,
        "highlights": vendor_data.highlights or [],
        "status": VendorStatus.PENDING,
        "subscription_plan": "free",
        "is_featured": False,
        "rating": 0.0,
        "total_reviews": 0,
        "is_verified": False,
        "media": [],
        "portfolio_urls": vendor_data.portfolio_urls or [],
        "services": vendor_data.services_offered or [],
        "details": details,
        "grocery_items": vendor_data.grocery_items or [],
        "dj_equipment": vendor_data.dj_equipment or [],
        "dj_packages": vendor_data.dj_packages or [],
        "dj_crew_size": vendor_data.dj_crew_size,
        "caterer_menu_items": vendor_data.caterer_menu_items or [],
        "caterer_price_per_plate": vendor_data.caterer_price_per_plate,
        "decorator_themes": vendor_data.decorator_themes or [],
        "decorator_inventory": vendor_data.decorator_inventory or [],
        "decorator_setup_types": vendor_data.decorator_setup_types or [],
        "venue_types": vendor_data.venue_types or [],
        "amenities": vendor_data.amenities or [],
        "pricing_options": vendor_data.pricing_options or [],
        "photo_gallery": vendor_data.photo_gallery or [],
        "floor_plans": vendor_data.floor_plans or [],
        "virtual_tour_url": vendor_data.virtual_tour_url,
        "makeup_specializations": vendor_data.makeup_specializations or [],
        "makeup_services": vendor_data.makeup_services or [],
        "before_after_gallery": vendor_data.before_after_gallery or [],
        "photo_services": vendor_data.photo_services or [],
        "photo_packages": vendor_data.photo_packages or [],
        "equipment_details": vendor_data.equipment_details or [],
        "transport_vehicles": vendor_data.transport_vehicles or [],
        "rental_duration_options": vendor_data.rental_duration_options or [],
        "driver_included": vendor_data.driver_included,
        "decoration_services": vendor_data.decoration_services,
        "mehandi_services": vendor_data.mehandi_services or [],
        "mehandi_pricing": vendor_data.mehandi_pricing or {},
        "onboarding_status": onboarding.get("status"),
        "onboarding_missing_required": onboarding.get("missing_required", []),
        "onboarding_missing_recommended": onboarding.get("missing_recommended", []),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "is_active": True,
    }
    await db.vendors.insert_one(vendor_doc)

    try:
        from email_service import send_vendor_registration_received
        await send_vendor_registration_received(
            vendor_data.email, vendor_data.owner_name, vendor_data.business_name
        )
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"Failed to send vendor registration email: {str(e)}")

    user = User(
        id=user_id,
        email=vendor_data.email,
        name=vendor_data.owner_name,
        phone=vendor_data.phone,
        role=UserRole.VENDOR,
    )
    access_token = create_access_token(
        data={"sub": user_id, "email": vendor_data.email, "role": UserRole.VENDOR}
    )

    return {
        "message": "Vendor registration submitted. You will receive an email once approved.",
        "access_token": access_token,
        "token_type": "bearer",
        "user": user.model_dump(),
        "vendor_status": VendorStatus.PENDING,
        "onboarding": onboarding,
    }
