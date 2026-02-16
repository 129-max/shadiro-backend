import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables FIRST, before any other imports
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

from fastapi import FastAPI, APIRouter, HTTPException, Depends, UploadFile, File, Form, Body
from fastapi.responses import JSONResponse
from starlette.middleware.cors import CORSMiddleware
import logging
import asyncio
from typing import List, Optional
from datetime import datetime, timezone, timedelta
import json
import socketio
from core.config import get_settings
from core.logging import configure_logging
from core.middleware import RequestContextLoggingMiddleware
from core.prometheus import PrometheusMetricsMiddleware, metrics_response
from core.exceptions import register_exception_handlers
from db.mongo import MongoManager, init_mongo, close_mongo
from integrations.razorpay_client import build_razorpay_client

from models import (
    UserCreate, UserLogin, User, Token, UserRole, VendorStatus,
    VendorCreate, Vendor, VendorCategory, MediaAsset, VendorType,
    EventCreate, Event,
    PackageCreate, Package,
    QuoteCreate, Quote, QuoteResponse, QuoteStatus,
    OrderCreate, Order, OrderStatus,
    VendorPayoutRequest, PayoutStatus,
    ReviewCreate, Review,
    BookingContext,
    PricingRule
)
from auth import (
    get_password_hash, verify_password, create_access_token,
    get_current_user, get_current_user_optional, require_role
)
from chat_service import build_chat_socket_server
from email_service import (
    send_welcome_email, send_quote_received_email,
    send_vendor_new_quote_request
)
from cloud_storage import upload_file, is_configured
from services.lead_scoring import compute_lead_score
from services.automation_engine import run_automation_worker
from services.automation_triggers import schedule_quote_followup, schedule_quote_sla_alert
from services.vendor_type import resolve_vendor_type, ensure_vendor_type
from services.audit_logger import log_audit_event

settings = get_settings()
configure_logging(settings.LOG_LEVEL)

mongo_manager = MongoManager(settings.MONGO_URL, settings.DB_NAME)
client = mongo_manager.client
db = mongo_manager.db

app = FastAPI(title=settings.APP_NAME)
app.add_middleware(RequestContextLoggingMiddleware)
app.add_middleware(PrometheusMetricsMiddleware)
init_mongo(app, mongo_manager)

sio, chat_gateway = build_chat_socket_server(db)
app.state.chat_gateway = chat_gateway

# Wrap app with Socket.IO
socket_app = socketio.ASGIApp(sio, app)

api_router = APIRouter(prefix="/api")


@app.get("/metrics", include_in_schema=False)
async def prometheus_metrics():
    return metrics_response()

RAZORPAY_KEY_ID = settings.RAZORPAY_KEY_ID
RAZORPAY_KEY_SECRET = settings.RAZORPAY_KEY_SECRET
razorpay_client = build_razorpay_client(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET)
app.state.razorpay_client = razorpay_client
app.state.settings = settings

logger = logging.getLogger(__name__)


def normalize_package_tier(tier_value: str) -> str:
    """Normalize legacy tiers to current labels."""
    if not tier_value:
        return tier_value
    mapping = {
        "silver": "basic",
        "gold": "standard",
        "platinum": "premium",
    }
    return mapping.get(str(tier_value).lower(), str(tier_value).lower())


async def ensure_payment_integrity_indexes():
    try:
        await db.payments.create_index(
            [("razorpay_payment_id", 1)],
            unique=True,
            sparse=True,
            name="uniq_payments_razorpay_payment_id",
        )
        await db.vendor_ledger.create_index(
            [("reference_id", 1)],
            unique=True,
            sparse=True,
            name="uniq_vendor_ledger_reference_id",
        )
    except Exception as e:
        logger.error(f"Failed to ensure payment integrity indexes: {str(e)}")


# AUTH ENDPOINTS
@api_router.post("/auth/register", response_model=Token)
async def register(user_data: UserCreate):
    existing = await db.users.find_one({"email": user_data.email}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    user_dict = user_data.model_dump()
    password = user_dict.pop("password")
    hashed_password = get_password_hash(password)
    
    user = User(**user_dict)
    user_doc = user.model_dump()
    user_doc["hashed_password"] = hashed_password
    user_doc["created_at"] = user_doc["created_at"].isoformat()
    
    await db.users.insert_one(user_doc)
    
    # Send welcome email asynchronously
    try:
        await send_welcome_email(user.email, user.name)
    except Exception as e:
        logger.error(f"Failed to send welcome email: {str(e)}")
    
    access_token = create_access_token(data={"sub": user.id, "email": user.email, "role": user.role})
    return Token(access_token=access_token, user=user)


@api_router.post("/auth/register-form", response_model=Token)
async def register_form(
    email: str = Form(...),
    name: str = Form(...),
    password: str = Form(...),
    phone: Optional[str] = Form(None),
    role: UserRole = Form(UserRole.USER),
):
    user_data = UserCreate(email=email, name=name, password=password, phone=phone, role=role)
    return await register(user_data)


@api_router.post("/auth/login", response_model=Token)
async def login(credentials: UserLogin):
    user_doc = await db.users.find_one({"email": credentials.email}, {"_id": 0})
    if not user_doc:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if not verify_password(credentials.password, user_doc["hashed_password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if isinstance(user_doc['created_at'], str):
        user_doc['created_at'] = datetime.fromisoformat(user_doc['created_at'])
    
    user_doc.pop("hashed_password", None)
    user = User(**user_doc)
    
    access_token = create_access_token(data={"sub": user.id, "email": user.email, "role": user.role})
    return Token(access_token=access_token, user=user)


@api_router.get("/auth/me", response_model=User)
async def get_me(current_user: dict = Depends(get_current_user)):
    user_doc = await db.users.find_one({"id": current_user["sub"]}, {"_id": 0})
    if not user_doc:
        raise HTTPException(status_code=404, detail="User not found")
    if isinstance(user_doc['created_at'], str):
        user_doc['created_at'] = datetime.fromisoformat(user_doc['created_at'])
    user_doc.pop("hashed_password", None)
    return User(**user_doc)


# VENDOR CATEGORIES
@api_router.get("/categories", response_model=List[VendorCategory])
async def get_categories():
    categories = await db.vendor_categories.find({}, {"_id": 0}).to_list(100)
    return categories


@api_router.post("/categories", response_model=VendorCategory)
async def create_category(category: VendorCategory, current_user: dict = Depends(require_role([UserRole.ADMIN]))):
    category_doc = category.model_dump()
    await db.vendor_categories.insert_one(category_doc)
    return category


# VENDOR ENDPOINTS
@api_router.post("/vendors", response_model=Vendor)
async def create_vendor(vendor_data: VendorCreate, current_user: dict = Depends(get_current_user)):
    vendor_payload = vendor_data.model_dump()
    vendor_payload["vendor_type"] = resolve_vendor_type(vendor_payload.get("category_id"), vendor_payload.get("vendor_type"))
    vendor = Vendor(**vendor_payload)
    vendor_doc = vendor.model_dump()
    vendor_doc["created_at"] = vendor_doc["created_at"].isoformat()
    await db.vendors.insert_one(vendor_doc)
    
    await db.users.update_one(
        {"id": vendor.user_id},
        {"$set": {"role": UserRole.VENDOR}}
    )
    
    return vendor


@api_router.get("/vendors", response_model=List[Vendor])
async def get_vendors(
    category_id: Optional[str] = None,
    city: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    search: Optional[str] = None
):
    # Only show approved vendors (or legacy vendors without status)
    query = {"is_active": True, "$or": [{"status": VendorStatus.APPROVED}, {"status": {"$exists": False}}]}
    
    if category_id:
        query["category_id"] = category_id
    if city:
        query["city"] = {"$regex": city, "$options": "i"}
    if min_price is not None or max_price is not None:
        query["base_price"] = {}
        if min_price is not None:
            query["base_price"]["$gte"] = min_price
        if max_price is not None:
            query["base_price"]["$lte"] = max_price
    if search:
        query["$or"] = [
            {"business_name": {"$regex": search, "$options": "i"}},
            {"description": {"$regex": search, "$options": "i"}}
        ]
    
    vendors = await db.vendors.find(query, {"_id": 0}).sort("rating", -1).to_list(100)
    # prefer vendors with higher acceptance_rate, then rating
    # if acceptance_rate not present, default to 0
    for v in vendors:
        v["acceptance_rate"] = v.get("acceptance_rate", 0)
    vendors.sort(key=lambda x: (x.get("acceptance_rate", 0), x.get("rating", 0)), reverse=True)
    
    for vendor in vendors:
        if isinstance(vendor.get('created_at'), str):
            vendor['created_at'] = datetime.fromisoformat(vendor['created_at'])
    
    return vendors


@api_router.get("/vendors/me", response_model=dict)
async def get_my_vendor(current_user: dict = Depends(get_current_user)):
    """Get current user's vendor profile (for vendor dashboard)."""
    vendor_doc = await db.vendors.find_one({"user_id": current_user["sub"]}, {"_id": 0})
    if not vendor_doc:
        raise HTTPException(status_code=404, detail="No vendor profile found")
    if isinstance(vendor_doc.get('created_at'), str):
        vendor_doc['created_at'] = datetime.fromisoformat(vendor_doc['created_at'])
    ensure_vendor_type(vendor_doc)
    return vendor_doc


@api_router.get("/vendors/me/earnings", response_model=dict)
async def get_vendor_earnings(current_user: dict = Depends(get_current_user)):
    """Return vendor earnings summary derived from ledger entries."""
    vendor_doc = await db.vendors.find_one({"user_id": current_user["sub"]}, {"_id": 0})
    if not vendor_doc:
        raise HTTPException(status_code=404, detail="No vendor profile found")

    ledger = await db.vendor_ledger.find({"vendor_id": vendor_doc["id"]}, {"_id": 0}).to_list(2000)
    total_orders = len(ledger)
    commission_deducted = round(sum(float(l.get("commission_amount") or 0) for l in ledger), 2)
    net_earnings = round(sum(float(l.get("net_amount") or 0) for l in ledger), 2)
    gateway_fees = round(sum(float(l.get("gateway_fee") or 0) for l in ledger), 2)
    payout_balance = float(vendor_doc.get("vendor_payout_balance") or 0)
    withdrawn_total = float(vendor_doc.get("withdrawn_amount") or 0)

    return {
        "vendor_id": vendor_doc["id"],
        "total_orders": total_orders,
        "commission_deducted": commission_deducted,
        "net_earnings": net_earnings,
        "gateway_fees": gateway_fees,
        "payout_balance": payout_balance,
        "withdrawn_total": withdrawn_total,
    }


@api_router.get("/vendors/me/ledger", response_model=List[dict])
async def get_vendor_ledger(current_user: dict = Depends(get_current_user)):
    vendor_doc = await db.vendors.find_one({"user_id": current_user["sub"]}, {"_id": 0, "id": 1})
    if not vendor_doc:
        raise HTTPException(status_code=404, detail="No vendor profile found")
    entries = await db.vendor_ledger.find(
        {"vendor_id": vendor_doc["id"]},
        {"_id": 0},
    ).sort("created_at", -1).to_list(200)
    return entries


@api_router.post("/vendors/me/payouts", response_model=dict)
async def request_vendor_payout(
    payload: dict = Body(...),
    current_user: dict = Depends(get_current_user),
):
    """Vendor requests payout of available balance."""
    vendor_doc = await db.vendors.find_one({"user_id": current_user["sub"]}, {"_id": 0})
    if not vendor_doc:
        raise HTTPException(status_code=404, detail="No vendor profile found")

    amount = float(payload.get("amount") or 0)
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be greater than zero")
    if amount > float(vendor_doc.get("vendor_payout_balance") or 0):
        raise HTTPException(status_code=400, detail="Amount exceeds available payout balance")

    payout = VendorPayoutRequest(
        vendor_id=vendor_doc["id"],
        amount=amount,
        status=PayoutStatus.PENDING,
    ).model_dump()
    payout["requested_at"] = payout["requested_at"].isoformat()
    await db.vendor_payouts.insert_one(payout)
    await log_audit_event(
        db,
        action_type="payout_request",
        performed_by="vendor",
        performed_by_id=current_user.get("sub"),
        entity_type="payout",
        entity_id=payout["id"],
        old_value={},
        new_value={"amount": amount, "status": PayoutStatus.PENDING},
    )
    return {"status": "success", "payout": payout}


@api_router.get("/vendors/me/payouts", response_model=List[dict])
async def list_vendor_payouts(current_user: dict = Depends(get_current_user)):
    vendor_doc = await db.vendors.find_one({"user_id": current_user["sub"]}, {"_id": 0, "id": 1})
    if not vendor_doc:
        raise HTTPException(status_code=404, detail="No vendor profile found")
    payouts = await db.vendor_payouts.find({"vendor_id": vendor_doc["id"]}, {"_id": 0}).sort("requested_at", -1).to_list(200)
    return payouts


@api_router.get("/vendors/{vendor_id}", response_model=Vendor)
async def get_vendor(vendor_id: str, current_user: Optional[dict] = Depends(get_current_user_optional)):
    vendor_doc = await db.vendors.find_one({"id": vendor_id}, {"_id": 0})
    if not vendor_doc:
        raise HTTPException(status_code=404, detail="Vendor not found")
    # Only show non-approved vendors to owner or admin
    status = vendor_doc.get("status", "approved")
    is_owner = current_user and (current_user["sub"] == vendor_doc.get("user_id"))
    is_admin = current_user and current_user.get("role") == UserRole.ADMIN
    if status not in (VendorStatus.APPROVED, "approved") and not (is_owner or is_admin):
        raise HTTPException(status_code=404, detail="Vendor not found")
    if isinstance(vendor_doc.get('created_at'), str):
        vendor_doc['created_at'] = datetime.fromisoformat(vendor_doc['created_at'])
    ensure_vendor_type(vendor_doc)
    return Vendor(**vendor_doc)


@api_router.put("/vendors/{vendor_id}", response_model=Vendor)
async def update_vendor(vendor_id: str, vendor_data: VendorCreate, current_user: dict = Depends(get_current_user)):
    existing = await db.vendors.find_one({"id": vendor_id}, {"_id": 0})
    if not existing:
        raise HTTPException(status_code=404, detail="Vendor not found")
    
    if existing["user_id"] != current_user["sub"] and current_user["role"] != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    update_data = vendor_data.model_dump(exclude_unset=True)
    if "category_id" in update_data or "vendor_type" in update_data:
        update_data["vendor_type"] = resolve_vendor_type(update_data.get("category_id") or existing.get("category_id"), update_data.get("vendor_type") or existing.get("vendor_type")).value
    await db.vendors.update_one({"id": vendor_id}, {"$set": update_data})
    
    updated_doc = await db.vendors.find_one({"id": vendor_id}, {"_id": 0})
    if isinstance(updated_doc.get('created_at'), str):
        updated_doc['created_at'] = datetime.fromisoformat(updated_doc['created_at'])
    ensure_vendor_type(updated_doc)
    return Vendor(**updated_doc)


@api_router.put("/vendors/{vendor_id}/pricing-rules", response_model=Vendor)
async def update_vendor_pricing_rules(
    vendor_id: str,
    rules: List[PricingRule],
    current_user: dict = Depends(get_current_user),
):
    vendor_doc = await db.vendors.find_one({"id": vendor_id}, {"_id": 0})
    if not vendor_doc:
        raise HTTPException(status_code=404, detail="Vendor not found")

    if vendor_doc["user_id"] != current_user["sub"] and current_user["role"] != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized")

    rules_payload = [rule.model_dump() for rule in (rules or [])]
    await db.vendors.update_one({"id": vendor_id}, {"$set": {"pricing_rules": rules_payload}})
    updated_doc = await db.vendors.find_one({"id": vendor_id}, {"_id": 0})
    if isinstance(updated_doc.get("created_at"), str):
        updated_doc["created_at"] = datetime.fromisoformat(updated_doc["created_at"])
    return Vendor(**updated_doc)


@api_router.post("/vendors/{vendor_id}/media", response_model=Vendor)
async def add_vendor_media(
    vendor_id: str,
    url: str = Form(...),
    alt_text: Optional[str] = Form(None),
    current_user: dict = Depends(get_current_user)
):
    vendor_doc = await db.vendors.find_one({"id": vendor_id}, {"_id": 0})
    if not vendor_doc:
        raise HTTPException(status_code=404, detail="Vendor not found")
    
    if vendor_doc["user_id"] != current_user["sub"] and current_user["role"] != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    media_list = vendor_doc.get("media", [])
    next_order = len(media_list)
    
    new_media = MediaAsset(url=url, alt_text=alt_text, order=next_order)
    media_list.append(new_media.model_dump())
    
    await db.vendors.update_one({"id": vendor_id}, {"$set": {"media": media_list}})
    
    updated_doc = await db.vendors.find_one({"id": vendor_id}, {"_id": 0})
    if isinstance(updated_doc.get('created_at'), str):
        updated_doc['created_at'] = datetime.fromisoformat(updated_doc['created_at'])
    return Vendor(**updated_doc)


@api_router.put("/vendors/{vendor_id}/media/reorder")
async def reorder_vendor_media(
    vendor_id: str,
    media_order: List[str],
    current_user: dict = Depends(get_current_user)
):
    vendor_doc = await db.vendors.find_one({"id": vendor_id}, {"_id": 0})
    if not vendor_doc:
        raise HTTPException(status_code=404, detail="Vendor not found")
    
    if vendor_doc["user_id"] != current_user["sub"] and current_user["role"] != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    media_list = vendor_doc.get("media", [])
    media_dict = {m["id"]: m for m in media_list}
    
    reordered_media = []
    for idx, media_id in enumerate(media_order):
        if media_id in media_dict:
            media = media_dict[media_id]
            media["order"] = idx
            reordered_media.append(media)
    
    await db.vendors.update_one({"id": vendor_id}, {"$set": {"media": reordered_media}})
    return {"message": "Media reordered successfully", "media": reordered_media}


# EVENT ENDPOINTS
@api_router.post("/events", response_model=Event)
async def create_event(event_data: EventCreate, current_user: dict = Depends(get_current_user)):
    # Ensure user_id is set to current user
    event_dict = event_data.model_dump()
    event_dict["user_id"] = current_user["sub"]
    
    event = Event(**event_dict)
    event_doc = event.model_dump()
    event_doc["created_at"] = event_doc["created_at"].isoformat()
    await db.events.insert_one(event_doc)
    return event


@api_router.get("/events", response_model=List[Event])
async def get_user_events(current_user: dict = Depends(get_current_user)):
    # Query events for current user
    events = await db.events.find({"user_id": current_user["sub"]}).to_list(100)
    
    result = []
    for event in events:
        # Convert created_at string to datetime if needed
        if isinstance(event.get('created_at'), str):
            event['created_at'] = datetime.fromisoformat(event['created_at'])
        # Convert MongoDB _id to string if present
        if '_id' in event:
            event['_id'] = str(event['_id'])
        result.append(event)
    
    return result


@api_router.get("/events/{event_id}", response_model=Event)
async def get_event(event_id: str, current_user: dict = Depends(get_current_user)):
    event_doc = await db.events.find_one({"id": event_id}, {"_id": 0})
    if not event_doc:
        raise HTTPException(status_code=404, detail="Event not found")
    if isinstance(event_doc.get('created_at'), str):
        event_doc['created_at'] = datetime.fromisoformat(event_doc['created_at'])
    return Event(**event_doc)


# PACKAGE ENDPOINTS
@api_router.post("/packages", response_model=Package)
async def create_package(package_data: PackageCreate, current_user: dict = Depends(get_current_user)):
    # Vendor-only package creation (admins allowed)
    if current_user.get("role") == UserRole.VENDOR:
        vendor_doc = await db.vendors.find_one({"user_id": current_user["sub"]}, {"_id": 0, "id": 1})
        if not vendor_doc or vendor_doc.get("id") != package_data.vendor_id:
            raise HTTPException(status_code=403, detail="Not authorized to create package for this vendor")

    package_dict = package_data.model_dump()
    package_dict["tier"] = normalize_package_tier(package_dict.get("tier"))
    package = Package(**package_dict)
    package_doc = package.model_dump()
    package_doc["created_at"] = package_doc["created_at"].isoformat()
    await db.packages.insert_one(package_doc)
    return package


@api_router.get("/packages", response_model=List[Package])
async def get_packages(
    vendor_id: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    min_guests: Optional[int] = None
):
    query = {"is_active": True}
    
    if vendor_id:
        query["vendor_id"] = vendor_id
    if min_price is not None or max_price is not None:
        query["price"] = {}
        if min_price is not None:
            query["price"]["$gte"] = min_price
        if max_price is not None:
            query["price"]["$lte"] = max_price
    if min_guests:
        query["$or"] = [
            {"max_guests": {"$gte": min_guests}},
            {"max_guests": None}
        ]
    
    packages = await db.packages.find(query, {"_id": 0}).to_list(100)
    for package in packages:
        package["tier"] = normalize_package_tier(package.get("tier"))
        if isinstance(package.get('created_at'), str):
            package['created_at'] = datetime.fromisoformat(package['created_at'])
    return packages


@api_router.get("/packages/{package_id}", response_model=Package)
async def get_package(package_id: str):
    package_doc = await db.packages.find_one({"id": package_id}, {"_id": 0})
    if not package_doc:
        raise HTTPException(status_code=404, detail="Package not found")
    package_doc["tier"] = normalize_package_tier(package_doc.get("tier"))
    if isinstance(package_doc.get('created_at'), str):
        package_doc['created_at'] = datetime.fromisoformat(package_doc['created_at'])
    return Package(**package_doc)


@api_router.put("/packages/{package_id}", response_model=Package)
async def update_package(package_id: str, package_data: PackageCreate, current_user: dict = Depends(get_current_user)):
    package_doc = await db.packages.find_one({"id": package_id}, {"_id": 0})
    if not package_doc:
        raise HTTPException(status_code=404, detail="Package not found")

    # Only vendor owner or admin can update
    if current_user.get("role") == UserRole.VENDOR:
        vendor_doc = await db.vendors.find_one({"user_id": current_user["sub"]}, {"_id": 0, "id": 1})
        if not vendor_doc or vendor_doc.get("id") != package_doc.get("vendor_id"):
            raise HTTPException(status_code=403, detail="Not authorized to update package")

    update_data = package_data.model_dump()
    update_data["tier"] = normalize_package_tier(update_data.get("tier"))
    await db.packages.update_one({"id": package_id}, {"$set": update_data})
    updated_doc = await db.packages.find_one({"id": package_id}, {"_id": 0})
    if isinstance(updated_doc.get("created_at"), str):
        updated_doc["created_at"] = datetime.fromisoformat(updated_doc["created_at"])
    return Package(**updated_doc)


# QUOTE ENDPOINTS
@api_router.post("/quotes", response_model=Quote)
async def create_quote(quote_data: QuoteCreate, current_user: dict = Depends(get_current_user)):
    vendor_doc = await db.vendors.find_one({"id": quote_data.vendor_id}, {"_id": 0})
    if not vendor_doc:
        raise HTTPException(status_code=404, detail="Vendor not found")
    if resolve_vendor_type(vendor_doc.get("category_id"), vendor_doc.get("vendor_type")) == VendorType.PRODUCT_VENDOR:
        raise HTTPException(status_code=400, detail="Grocery vendors do not accept quotes")
    quote = Quote(**quote_data.model_dump())
    quote_doc = quote.model_dump()
    quote_doc["created_at"] = quote_doc["created_at"].isoformat()
    await db.quotes.insert_one(quote_doc)

    # Schedule follow-up and SLA alerts (best-effort)
    try:
        followup_hours = int(os.environ.get("QUOTE_FOLLOWUP_HOURS", "24"))
        sla_hours = int(os.environ.get("QUOTE_SLA_HOURS", "6"))
        await schedule_quote_followup(db, quote_doc, hours=followup_hours)
        await schedule_quote_sla_alert(db, quote_doc, hours=sla_hours)
    except Exception as e:
        logger.warning("Failed to schedule automation for quote %s: %s", quote_doc.get("id"), e)
    
    # Send email notification to vendor
    try:
        vendor_doc = await db.vendors.find_one({"id": quote.vendor_id}, {"_id": 0})
        if vendor_doc:
            vendor_user = await db.users.find_one({"id": vendor_doc["user_id"]}, {"_id": 0})
            if vendor_user:
                await send_vendor_new_quote_request(
                    vendor_user["email"],
                    vendor_doc["business_name"],
                    current_user.get("email", "User"),
                    quote.requested_services
                )
    except Exception as e:
        logger.error(f"Failed to send vendor notification email: {str(e)}")
    
    return quote


@api_router.post("/quotes/attachments")
async def upload_quote_attachment(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    """Upload a quote attachment (image/pdf) and return hosted URL."""
    if not is_configured():
        raise HTTPException(status_code=400, detail="Cloud storage not configured")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file")

    filename = file.filename or "attachment"
    content_type = file.content_type or "application/octet-stream"
    resource_type = "image" if content_type.startswith("image/") else "raw"

    url = await upload_file(content, filename=filename, folder="shadiro/quotes", resource_type=resource_type)
    if not url:
        raise HTTPException(status_code=500, detail="Upload failed")

    return {
        "url": url,
        "filename": filename,
        "content_type": content_type,
        "size": len(content),
    }


@api_router.get("/quotes", response_model=List[Quote])
async def get_quotes(
    vendor_id: Optional[str] = None,
    user_id: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    query = {}
    if vendor_id:
        query["vendor_id"] = vendor_id
    if user_id:
        query["user_id"] = user_id
    
    if current_user["role"] == UserRole.USER:
        query["user_id"] = current_user["sub"]
    elif current_user["role"] == UserRole.VENDOR:
        vendor = await db.vendors.find_one({"user_id": current_user["sub"]}, {"_id": 0})
        if vendor:
            query["vendor_id"] = vendor["id"]
    
    quotes = await db.quotes.find(query, {"_id": 0}).to_list(100)

    # Enrich vendor view with lead scores
    if current_user["role"] in (UserRole.VENDOR, UserRole.ADMIN):
        event_ids = {q.get("event_id") for q in quotes if q.get("event_id")}
        user_ids = {q.get("user_id") for q in quotes if q.get("user_id")}
        vendor_ids = {q.get("vendor_id") for q in quotes if q.get("vendor_id")}

        events_map = {}
        if event_ids:
            cursor = db.events.find({"id": {"$in": list(event_ids)}}, {"_id": 0})
            for event in await cursor.to_list(len(event_ids)):
                events_map[event["id"]] = event

        vendors_map = {}
        if vendor_ids:
            cursor = db.vendors.find({"id": {"$in": list(vendor_ids)}}, {"_id": 0})
            for vendor in await cursor.to_list(len(vendor_ids)):
                vendors_map[vendor["id"]] = vendor

        user_history_counts = {}
        for user_id in user_ids:
            count = await db.orders.count_documents({"user_id": user_id})
            user_history_counts[user_id] = count

        for quote in quotes:
            event_doc = events_map.get(quote.get("event_id"), {})
            vendor_doc = vendors_map.get(quote.get("vendor_id"), {})
            history_count = user_history_counts.get(quote.get("user_id"), 0)
            score_data = compute_lead_score(event_doc or {}, vendor_doc or {}, history_count)
            quote["lead_score"] = score_data["score"]
            quote["lead_score_label"] = score_data["label"]
            quote["lead_score_reasons"] = score_data["reasons"]
    for quote in quotes:
        if isinstance(quote.get('created_at'), str):
            quote['created_at'] = datetime.fromisoformat(quote['created_at'])
        if quote.get('responded_at') and isinstance(quote['responded_at'], str):
            quote['responded_at'] = datetime.fromisoformat(quote['responded_at'])
    return quotes


@api_router.put("/quotes/{quote_id}/respond", response_model=Quote)
async def respond_to_quote(quote_id: str, response: QuoteResponse, current_user: dict = Depends(get_current_user)):
    quote_doc = await db.quotes.find_one({"id": quote_id}, {"_id": 0})
    if not quote_doc:
        raise HTTPException(status_code=404, detail="Quote not found")
    
    vendor = await db.vendors.find_one({"user_id": current_user["sub"]}, {"_id": 0})
    if not vendor or vendor["id"] != quote_doc["vendor_id"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    if resolve_vendor_type(vendor.get("category_id"), vendor.get("vendor_type")) == VendorType.PRODUCT_VENDOR:
        raise HTTPException(status_code=400, detail="Grocery vendors do not respond to quotes")
    
    update_data = {
        "status": QuoteStatus.RESPONDED,
        "quoted_price": response.quoted_price,
        "response_message": response.response_message,
        "services_offered": response.services_offered,
        "responded_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.quotes.update_one({"id": quote_id}, {"$set": update_data})
    
    # Send email notification to user
    try:
        user_doc = await db.users.find_one({"id": quote_doc["user_id"]}, {"_id": 0})
        if user_doc:
            await send_quote_received_email(
                user_doc["email"],
                user_doc["name"],
                vendor["business_name"],
                response.quoted_price
            )
    except Exception as e:
        logger.error(f"Failed to send quote response email: {str(e)}")
    
    updated_doc = await db.quotes.find_one({"id": quote_id}, {"_id": 0})
    if isinstance(updated_doc.get('created_at'), str):
        updated_doc['created_at'] = datetime.fromisoformat(updated_doc['created_at'])
    if updated_doc.get('responded_at') and isinstance(updated_doc['responded_at'], str):
        updated_doc['responded_at'] = datetime.fromisoformat(updated_doc['responded_at'])
    return Quote(**updated_doc)


# ORDER ENDPOINTS
@api_router.post("/orders", response_model=Order)
async def create_order(order_data: OrderCreate, current_user: dict = Depends(get_current_user)):
    order_payload = order_data.model_dump()
    # enforce ownership
    order_payload["user_id"] = current_user["sub"]

    booking_ctx = order_payload.get("booking_context") or BookingContext.SERVICE
    if isinstance(booking_ctx, BookingContext):
        booking_ctx_value = booking_ctx.value
    else:
        booking_ctx_value = str(booking_ctx).upper()
    if booking_ctx_value != BookingContext.SERVICE.value:
        raise HTTPException(status_code=400, detail="Service bookings must use SERVICE context")
    order_payload["booking_context"] = BookingContext.SERVICE.value

    # Validate event association and location
    event_doc = await db.events.find_one({"id": order_payload.get("event_id")}, {"_id": 0})
    if not event_doc:
        raise HTTPException(status_code=404, detail="Event not found")
    if event_doc.get("user_id") and event_doc.get("user_id") != current_user["sub"]:
        raise HTTPException(status_code=403, detail="Event does not belong to user")
    payload_city = order_payload.get("event_city") or order_payload.get("event_location")
    if not (event_doc.get("location") or event_doc.get("city") or payload_city):
        raise HTTPException(status_code=400, detail="Event location is required for service bookings")
    order_payload["event_location"] = order_payload.get("event_location") or event_doc.get("location") or payload_city
    order_payload["event_city"] = order_payload.get("event_city") or event_doc.get("city") or event_doc.get("location") or payload_city
    order_payload.setdefault("event_date", event_doc.get("date"))
    # Server-side pricing validation to prevent tampering
    pricing_mode = order_payload.get("pricing_mode") or "base"
    selected_items = order_payload.get("selected_items") or []

    if order_payload.get("vendor_id"):
        vendor_doc = await db.vendors.find_one({"id": order_payload.get("vendor_id")}, {"_id": 0})
        if not vendor_doc:
            raise HTTPException(status_code=404, detail="Vendor not found")
        if resolve_vendor_type(vendor_doc.get("category_id"), vendor_doc.get("vendor_type")) == VendorType.PRODUCT_VENDOR:
            raise HTTPException(status_code=400, detail="Grocery vendors require grocery checkout")

    if order_payload.get("package_id"):
        package_doc = await db.packages.find_one({"id": order_payload.get("package_id")}, {"_id": 0})
        if not package_doc:
            raise HTTPException(status_code=404, detail="Package not found")
        if order_payload.get("vendor_id") and package_doc.get("vendor_id") != order_payload.get("vendor_id"):
            raise HTTPException(status_code=400, detail="Package does not belong to vendor")
        order_payload["total_amount"] = float(package_doc.get("price", 0))
        pricing_mode = "package"
        # Use server package services list if provided
        if package_doc.get("services_included"):
            order_payload["services"] = package_doc.get("services_included")
    elif selected_items and order_payload.get("vendor_id"):
        # custom package: recompute price from service items
        definition = await db.service_definitions.find_one({"vendor_id": order_payload.get("vendor_id")}, {"_id": 0})
        items_map = {i.get("id"): i for i in (definition.get("service_items", []) if definition else [])}
        normalized_items = []
        computed_total = 0.0
        for item in selected_items:
            item_id = item.get("id") or item.get("item_id")
            qty = int(item.get("qty") or item.get("quantity") or 1)
            if not item_id or item_id not in items_map:
                raise HTTPException(status_code=400, detail="Invalid item selection")
            db_item = items_map[item_id]
            unit_price = float(db_item.get("unit_price", 0))
            total_price = unit_price * max(qty, 1)
            computed_total += total_price
            normalized_items.append({
                "item_id": item_id,
                "name": db_item.get("name"),
                "qty": max(qty, 1),
                "unit_price": unit_price,
                "unit": db_item.get("unit", "item"),
                "total_price": total_price,
            })
        order_payload["selected_items"] = normalized_items
        order_payload["total_amount"] = computed_total
        pricing_mode = "custom"
    elif order_payload.get("vendor_id"):
        # fallback to vendor base_price if available
        vendor_doc = await db.vendors.find_one({"id": order_payload.get("vendor_id")}, {"_id": 0})
        if vendor_doc and vendor_doc.get("base_price"):
            multiplier = max(len(order_payload.get("services") or []), 1)
            order_payload["total_amount"] = float(vendor_doc.get("base_price")) * multiplier
        pricing_mode = "base"

    order_payload["pricing_mode"] = pricing_mode
    order_payload["ai_context_address"] = {
        "address_type": "event",
        "city": order_payload.get("event_city"),
        "location": order_payload.get("event_location"),
        "venue_type": order_payload.get("venue_type"),
    }

    order = Order(**order_payload)
    order_doc = order.model_dump()
    order_doc["created_at"] = order_doc["created_at"].isoformat()
    await db.orders.insert_one(order_doc)
    return order


@api_router.get("/orders", response_model=List[Order])
async def get_orders(current_user: dict = Depends(get_current_user)):
    query = {}
    if current_user["role"] == UserRole.USER:
        query["user_id"] = current_user["sub"]
    elif current_user["role"] == UserRole.VENDOR:
        vendor = await db.vendors.find_one({"user_id": current_user["sub"]}, {"_id": 0})
        if vendor:
            query["vendor_id"] = vendor["id"]
    
    orders = await db.orders.find(query, {"_id": 0}).to_list(100)
    for order in orders:
        if isinstance(order.get('created_at'), str):
            order['created_at'] = datetime.fromisoformat(order['created_at'])
    return orders


@api_router.get("/orders/{order_id}", response_model=Order)
async def get_order(order_id: str, current_user: dict = Depends(get_current_user)):
    order_doc = await db.orders.find_one({"id": order_id}, {"_id": 0})
    if not order_doc:
        raise HTTPException(status_code=404, detail="Order not found")
    if isinstance(order_doc.get('created_at'), str):
        order_doc['created_at'] = datetime.fromisoformat(order_doc['created_at'])
    return Order(**order_doc)


# REVIEW ENDPOINTS
@api_router.post("/reviews", response_model=Review)
async def create_review(review_data: ReviewCreate, current_user: dict = Depends(get_current_user)):
    review = Review(**review_data.model_dump())
    review_doc = review.model_dump()
    review_doc["created_at"] = review_doc["created_at"].isoformat()
    await db.reviews.insert_one(review_doc)
    
    reviews = await db.reviews.find({"vendor_id": review.vendor_id}, {"_id": 0, "rating": 1}).to_list(1000)
    avg_rating = sum(r["rating"] for r in reviews) / len(reviews) if reviews else 0
    
    await db.vendors.update_one(
        {"id": review.vendor_id},
        {"$set": {"rating": round(avg_rating, 1), "total_reviews": len(reviews)}}
    )
    
    return review


@api_router.get("/reviews", response_model=List[Review])
async def get_reviews(vendor_id: Optional[str] = None):
    query = {}
    if vendor_id:
        query["vendor_id"] = vendor_id
    
    reviews = await db.reviews.find(query, {"_id": 0}).sort("created_at", -1).to_list(100)
    for review in reviews:
        if isinstance(review.get('created_at'), str):
            review['created_at'] = datetime.fromisoformat(review['created_at'])
    return reviews


@api_router.get("/")
async def root():
    return {"message": "Welcome to Shadiro API"}


# CHAT ENDPOINTS
@api_router.post("/chats")
async def create_chat(payload: dict = Body(...), current_user: dict = Depends(get_current_user)):
    """Create or get existing chat between user and vendor"""
    user_id = payload.get("user_id") or current_user.get("sub")
    vendor_id = payload.get("vendor_id")
    if not vendor_id:
        raise HTTPException(status_code=400, detail="vendor_id is required")
    chat_id = f"{user_id}_{vendor_id}"
    
    chat = await db.chats.find_one({"id": chat_id}, {"_id": 0})
    if chat:
        return chat
    
    chat_doc = {
        "id": chat_id,
        "user_id": user_id,
        "vendor_id": vendor_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "last_message": None,
        "last_message_at": None
    }
    await db.chats.insert_one(chat_doc)
    return chat_doc


@api_router.get("/chats")
async def get_user_chats(current_user: dict = Depends(get_current_user)):
    """Get all chats for current user"""
    user_id = current_user["sub"]
    
    # Get chats where user is participant
    query = {"$or": [{"user_id": user_id}, {"vendor_id": user_id}]}
    chats = await db.chats.find(query, {"_id": 0}).to_list(100)
    return chats


@api_router.get("/chats/{chat_id}/messages")
async def get_chat_messages(
    chat_id: str,
    limit: int = 50,
    before: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """Get messages in a chat with pagination"""
    query = {"chat_id": chat_id}
    if before:
        query["timestamp"] = {"$lt": before}
    cursor = db.chat_messages.find(query, {"_id": 0}).sort("timestamp", -1).limit(limit)
    messages = await cursor.to_list(limit)
    messages.reverse()  # chronological order
    return messages


@api_router.post("/chats/{chat_id}/messages/read")
async def mark_chat_read(chat_id: str, current_user: dict = Depends(get_current_user)):
    """Mark all messages from others as read (call when user views chat)"""
    await db.chat_messages.update_many(
        {"chat_id": chat_id, "sender_id": {"$ne": current_user["sub"]}},
        {"$set": {"read": True}}
    )
    return {"message": "Marked as read"}


@api_router.post("/chats/{chat_id}/messages")
async def save_chat_message(
    chat_id: str,
    message: str = Form(...),
    sender_id: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """Save a chat message to database"""
    message_doc = {
        "id": str(uuid.uuid4()),
        "chat_id": chat_id,
        "message": message,
        "sender_id": sender_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "read": False
    }
    
    await db.chat_messages.insert_one(message_doc)
    
    # Update last message in chat
    await db.chats.update_one(
        {"id": chat_id},
        {"$set": {
            "last_message": message,
            "last_message_at": message_doc["timestamp"]
        }}
    )
    
    return message_doc


import uuid


app.include_router(api_router)
from routers.vendor_registration import router as vendor_reg_router
from routers.admin import router as admin_router
app.include_router(vendor_reg_router)
app.include_router(admin_router)
from routers.bookings import router as bookings_router
app.include_router(bookings_router)
from routers.notifications import router as notifications_router
app.include_router(notifications_router)
from routers.services import router as services_router
app.include_router(services_router)
from routers.grocery import router as grocery_router
app.include_router(grocery_router)
from routers.recommendations import router as recommendations_router
app.include_router(recommendations_router)
from routers.assistant import router as assistant_router
app.include_router(assistant_router)
from routers.vendor_onboarding import router as vendor_onboarding_router
app.include_router(vendor_onboarding_router)
from routers.pricing import router as pricing_router
app.include_router(pricing_router)
from routers.automation import router as automation_router
app.include_router(automation_router)
from routers.vendor_verification import router as vendor_verification_router
app.include_router(vendor_verification_router)
from routers.disputes import router as disputes_router
app.include_router(disputes_router)
from routers.booking_risk import router as booking_risk_router
app.include_router(booking_risk_router)
from modules.payments.router import router as payments_router
app.include_router(payments_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=settings.CORS_ORIGINS.split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

@app.on_event("startup")
async def start_automation_worker():
    await ensure_payment_integrity_indexes()
    # Background worker for automation schedules
    if not hasattr(app.state, "automation_task"):
        app.state.automation_task = asyncio.create_task(run_automation_worker(db))


@app.on_event("shutdown")
async def shutdown_db_client():
    close_mongo(app)
