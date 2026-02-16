from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field, ConfigDict


# --- Enums ------------------------------------------------------------------
class UserRole(str, Enum):
    USER = "user"
    VENDOR = "vendor"
    ADMIN = "admin"


class VendorType(str, Enum):
    SERVICE_VENDOR = "service_vendor"
    PRODUCT_VENDOR = "product_vendor"


class EventType(str, Enum):
    WEDDING = "wedding"
    CORPORATE = "corporate"
    BIRTHDAY = "birthday"
    ANNIVERSARY = "anniversary"
    OTHER = "other"


class VendorStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    SUSPENDED = "suspended"
    REJECTED = "rejected"


class SubscriptionPlan(str, Enum):
    FREE = "free"
    BASIC = "basic"
    PRO = "pro"
    ENTERPRISE = "enterprise"


class PackageTier(str, Enum):
    BASIC = "basic"
    STANDARD = "standard"
    PREMIUM = "premium"
    CUSTOM = "custom"
    SILVER = "silver"
    GOLD = "gold"
    PLATINUM = "platinum"


class CopilotTone(str, Enum):
    FORMAL = "formal"
    QUICK = "quick"
    CONCISE = "concise"


class QuoteStatus(str, Enum):
    PENDING = "pending"
    RESPONDED = "responded"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


# --- Copilot request/response DTOs ---
class QuoteDraftRequest(BaseModel):
    quote_id: Optional[str] = None
    vendor_id: Optional[str] = None
    event_id: Optional[str] = None
    category_id: Optional[str] = None
    requested_services: List[str] = []
    message: Optional[str] = None
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    tone: Optional[CopilotTone] = None


class QuoteDraftResponse(BaseModel):
    draft: str
    reasoning: str
    upsells: List[str] = []
    suggested_price: Optional[float] = None
    provider: str
    ai_enabled: bool = True
    confidence: float = 0.0
    metadata: Dict[str, Any] = {}


class NegotiationSummaryRequest(BaseModel):
    chat_id: Optional[str] = None
    messages: List[Dict[str, Any]] = []


class NegotiationSummaryResponse(BaseModel):
    summary: str
    key_points: List[str] = []
    next_steps: List[str] = []
    provider: str
    ai_enabled: bool = True
    confidence: float = 0.0
    metadata: Dict[str, Any] = {}


class ReplySuggestRequest(BaseModel):
    chat_id: Optional[str] = None
    messages: List[Dict[str, Any]] = []
    tone: Optional[CopilotTone] = None


class ReplySuggestResponse(BaseModel):
    suggestions: List[str] = []
    tone: Optional[str] = None
    provider: str
    ai_enabled: bool = True
    confidence: float = 0.0
    metadata: Dict[str, Any] = {}


class OrderStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


class PaymentStatus(str, Enum):
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    REFUNDED = "refunded"


class BookingContext(str, Enum):
    GROCERY = "GROCERY"
    SERVICE = "SERVICE"


class AddressType(str, Enum):
    DELIVERY = "delivery"
    EVENT = "event"


# --- User models ------------------------------------------------------------
class UserBase(BaseModel):
    email: EmailStr
    name: str
    phone: Optional[str] = None
    role: UserRole = UserRole.USER


class UserCreate(UserBase):
    password: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class User(UserBase):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_active: bool = True


# --- Vendor / category ------------------------------------------------------
class VendorCategory(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    slug: str
    description: Optional[str] = None
    icon: Optional[str] = None
    image_url: Optional[str] = None


class MediaAsset(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    url: str
    alt_text: Optional[str] = None
    order: int = 0


class VendorBase(BaseModel):
    business_name: str
    category_id: str
    vendor_type: VendorType = VendorType.SERVICE_VENDOR
    commission_percentage: Optional[float] = None
    minimum_commission: Optional[float] = None
    description: Optional[str] = None
    location: Optional[str] = None
    city: Optional[str] = None
    base_price: Optional[float] = None
    rating: float = 0.0
    total_reviews: int = 0
    is_verified: bool = False
    pricing_rules: List[Dict[str, Any]] = []
    verification_status: Optional[str] = None
    verification_documents: List[Dict[str, Any]] = []


class VendorCreate(VendorBase):
    user_id: str


# Category specific atoms
class GroceryItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    category: Optional[str] = None
    unit: str = "kg"
    unit_price: float
    availability: str = "in_stock"
    quality_grade: Optional[str] = None
    minimum_order_quantity: Optional[float] = None
    image_url: Optional[str] = None


class DJEquipmentItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: Optional[str] = None
    included: bool = True
    unit_price: Optional[float] = None


class DJPackage(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    duration_hours: int
    price: float
    includes: List[str] = []


class CatererMenuItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    category: Optional[str] = None
    unit_price: float
    dietary_options: List[str] = []
    is_available: bool = True


class DecorTheme(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: Optional[str] = None
    price: Optional[float] = None


class DecorInventoryItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    category: Optional[str] = None
    rental_price: Optional[float] = None
    quantity: Optional[int] = None


class DecorSetupType(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    included: bool = True
    price: Optional[float] = None


class VenuePricingOption(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    label: str
    unit: str = "per_day"
    price: float


class MakeupService(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    price: float


class PhotoPackage(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    hours: int
    price: float
    deliverables: List[str] = []


class TransportVehicle(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    category: Optional[str] = None
    capacity: Optional[int] = None
    price: Optional[float] = None
    unit: str = "per_day"


class MehandiService(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    price: float
    unit: str = "per_hand"


class VendorRegistration(BaseModel):
    business_name: str
    owner_name: str
    email: EmailStr
    phone: str
    password: str
    category_id: str
    city: str
    service_areas: List[str] = []
    years_of_experience: Optional[int] = None
    price_min: Optional[float] = None
    price_max: Optional[float] = None
    description: Optional[str] = None
    highlights: List[str] = []
    delivery_radius: Optional[str] = None
    delivery_schedule: Optional[str] = None
    product_catalog: Optional[List[Dict[str, Any]]] = None
    minimum_order_quantity: Optional[float] = None
    quality_grade: Optional[str] = None
    venue_types: Optional[List[str]] = None
    amenities: Optional[List[str]] = None
    capacity_min: Optional[int] = None
    capacity_max: Optional[int] = None
    pricing_model: Optional[str] = None
    availability_calendar: Optional[str] = None
    cancellation_policy: Optional[str] = None
    portfolio_urls: Optional[List[str]] = None
    services_offered: Optional[List[str]] = None
    package_tiers: Optional[List[str]] = None
    team_size: Optional[int] = None
    specializations: Optional[List[str]] = None
    service_menu: Optional[List[Dict[str, Any]]] = None
    products_used: Optional[List[str]] = None
    travel_charges: Optional[str] = None
    trial_availability: Optional[bool] = None
    packages: Optional[List[Dict[str, Any]]] = None
    delivery_timeline: Optional[str] = None
    raw_footage_policy: Optional[str] = None
    themes: Optional[List[str]] = None
    rental_items: Optional[List[str]] = None
    cuisine_specializations: Optional[List[str]] = None
    menu_items: Optional[List[Dict[str, Any]]] = None
    dietary_options: Optional[List[str]] = None
    service_style: Optional[List[str]] = None
    tasting_availability: Optional[bool] = None
    food_safety_certifications: Optional[List[str]] = None
    performance_type: Optional[str] = None
    genres: Optional[List[str]] = None
    performance_packages: Optional[List[Dict[str, Any]]] = None
    equipment_included: Optional[bool] = None
    video_samples: Optional[List[str]] = None
    fleet_details: Optional[List[Dict[str, Any]]] = None
    vehicle_categories: Optional[List[str]] = None
    pricing_structure: Optional[str] = None
    insurance_coverage: Optional[str] = None
    design_styles: Optional[List[str]] = None
    application_time_estimates: Optional[str] = None
    home_service: Optional[bool] = None
    details: Dict[str, Any] = {}
    grocery_items: Optional[List[GroceryItem]] = None
    dj_equipment: Optional[List[DJEquipmentItem]] = None
    dj_packages: Optional[List[DJPackage]] = None
    dj_crew_size: Optional[int] = None
    caterer_menu_items: Optional[List[CatererMenuItem]] = None
    caterer_price_per_plate: Optional[float] = None
    decorator_themes: Optional[List[DecorTheme]] = None
    decorator_inventory: Optional[List[DecorInventoryItem]] = None
    decorator_setup_types: Optional[List[DecorSetupType]] = None
    pricing_rules: Optional[List[Dict[str, Any]]] = None
    pricing_options: Optional[List[VenuePricingOption]] = None
    photo_gallery: Optional[List[str]] = None
    floor_plans: Optional[List[str]] = None
    virtual_tour_url: Optional[str] = None
    makeup_specializations: Optional[List[str]] = None
    makeup_services: Optional[List[MakeupService]] = None
    before_after_gallery: Optional[List[str]] = None
    photo_services: Optional[List[str]] = None
    photo_packages: Optional[List[PhotoPackage]] = None
    equipment_details: Optional[List[str]] = None
    transport_vehicles: Optional[List[TransportVehicle]] = None
    rental_duration_options: Optional[List[str]] = None
    driver_included: Optional[bool] = None
    decoration_services: Optional[bool] = None
    mehandi_services: Optional[List[MehandiService]] = None
    mehandi_pricing: Optional[Dict[str, Any]] = None
    onboarding_status: Optional[str] = None
    onboarding_missing_required: List[str] = []
    onboarding_missing_recommended: List[str] = []


class Vendor(VendorBase):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    owner_name: Optional[str] = None
    phone: Optional[str] = None
    service_areas: List[str] = []
    years_of_experience: Optional[int] = None
    price_min: Optional[float] = None
    price_max: Optional[float] = None
    highlights: List[str] = []
    profile_image_url: Optional[str] = None
    portfolio_urls: List[str] = []
    status: VendorStatus = VendorStatus.PENDING
    subscription_plan: SubscriptionPlan = SubscriptionPlan.FREE
    is_featured: bool = False
    media: List[MediaAsset] = []
    services: List[str] = []
    details: Dict[str, Any] = {}
    grocery_items: List[GroceryItem] = []
    dj_equipment: List[DJEquipmentItem] = []
    dj_packages: List[DJPackage] = []
    dj_crew_size: Optional[int] = None
    caterer_menu_items: List[CatererMenuItem] = []
    caterer_price_per_plate: Optional[float] = None
    decorator_themes: List[DecorTheme] = []
    decorator_inventory: List[DecorInventoryItem] = []
    decorator_setup_types: List[DecorSetupType] = []
    venue_types: List[str] = []
    amenities: List[str] = []
    capacity_min: Optional[int] = None
    capacity_max: Optional[int] = None
    pricing_model: Optional[str] = None
    pricing_options: List[VenuePricingOption] = []
    availability_calendar: Optional[str] = None
    cancellation_policy: Optional[str] = None
    photo_gallery: List[str] = []
    floor_plans: List[str] = []
    virtual_tour_url: Optional[str] = None
    makeup_specializations: List[str] = []
    makeup_services: List[MakeupService] = []
    before_after_gallery: List[str] = []
    photo_services: List[str] = []
    photo_packages: List[PhotoPackage] = []
    equipment_details: List[str] = []
    transport_vehicles: List[TransportVehicle] = []
    rental_duration_options: List[str] = []
    driver_included: Optional[bool] = None
    decoration_services: Optional[bool] = None
    mehandi_services: List[MehandiService] = []
    mehandi_pricing: Dict[str, Any] = {}
    onboarding_status: Optional[str] = None
    onboarding_missing_required: List[str] = []
    onboarding_missing_recommended: List[str] = []
    accepted_count: int = 0
    rejected_count: int = 0
    completed_count: int = 0
    emergency_count: int = 0
    acceptance_rate: float = 0.0
    reliability_score: float = 100.0
    visibility_score: float = 1.0
    is_available: bool = True
    availability_note: Optional[str] = None
    next_available_date: Optional[str] = None
    vendor_payout_balance: float = 0.0
    withdrawn_amount: float = 0.0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class VendorOnboardingUpdate(BaseModel):
    """Payload for onboarding update/patch."""
    business_name: Optional[str] = None
    owner_name: Optional[str] = None
    city: Optional[str] = None
    service_areas: Optional[List[str]] = None
    delivery_radius: Optional[str] = None
    delivery_schedule: Optional[str] = None
    product_catalog: Optional[List[Dict[str, Any]]] = None
    services_offered: Optional[List[str]] = None
    capacity_min: Optional[int] = None
    capacity_max: Optional[int] = None
    venue_types: Optional[List[str]] = None
    amenities: Optional[List[str]] = None
    pricing_model: Optional[str] = None
    pricing_options: Optional[List[Dict[str, Any]]] = None
    dj_equipment: Optional[List[DJEquipmentItem]] = None
    dj_packages: Optional[List[DJPackage]] = None
    caterer_menu_items: Optional[List[CatererMenuItem]] = None
    caterer_price_per_plate: Optional[float] = None
    decorator_themes: Optional[List[DecorTheme]] = None
    decorator_inventory: Optional[List[DecorInventoryItem]] = None
    decorator_setup_types: Optional[List[DecorSetupType]] = None
    makeup_services: Optional[List[MakeupService]] = None
    photo_packages: Optional[List[PhotoPackage]] = None
    transport_vehicles: Optional[List[TransportVehicle]] = None
    mehandi_services: Optional[List[MehandiService]] = None
    onboarding_status: Optional[str] = None
    onboarding_missing_required: Optional[List[str]] = None
    onboarding_missing_recommended: Optional[List[str]] = None
    details: Optional[Dict[str, Any]] = None

# --- Events / quotes --------------------------------------------------------
class EventBase(BaseModel):
    user_id: str
    event_type: EventType
    title: str
    date: str
    location: Optional[str] = None
    city: Optional[str] = None
    venue_type: Optional[str] = None
    map_pin: Optional[Dict[str, float]] = None
    guest_count: Optional[int] = None
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    description: Optional[str] = None


class EventCreate(EventBase):
    pass


class Event(EventBase):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_active: bool = True


class QuoteBase(BaseModel):
    event_id: str
    vendor_id: str
    user_id: str
    requested_services: List[str] = []
    message: Optional[str] = None


class QuoteCreate(QuoteBase):
    attachments: List[Dict[str, Any]] = []


class QuoteResponse(BaseModel):
    quote_id: str
    quoted_price: float
    response_message: Optional[str] = None
    services_offered: List[str] = []


class Quote(QuoteBase):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: QuoteStatus = QuoteStatus.PENDING
    quoted_price: Optional[float] = None
    response_message: Optional[str] = None
    services_offered: List[str] = []
    attachments: List[Dict[str, Any]] = []
    lead_score: Optional[int] = None
    lead_score_label: Optional[str] = None
    lead_score_reasons: List[str] = []
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    responded_at: Optional[datetime] = None


# --- Packages ---------------------------------------------------------------
class PackageBase(BaseModel):
    vendor_id: str
    name: str
    description: Optional[str] = None
    tier: PackageTier = PackageTier.BASIC
    price: float = 0.0
    min_guests: Optional[int] = None
    max_guests: Optional[int] = None
    services_included: List[str] = []
    items_included: List[Dict[str, Any]] = []
    is_active: bool = True


class PackageCreate(PackageBase):
    pass


class Package(PackageBase):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# --- Orders / bookings / payments ------------------------------------------
class OrderBase(BaseModel):
    user_id: str
    vendor_id: Optional[str] = None
    event_id: str
    package_id: Optional[str] = None
    quote_id: Optional[str] = None
    total_amount: float
    commission_percentage: Optional[float] = None
    minimum_commission: Optional[float] = None
    commission_amount: Optional[float] = None
    vendor_payout_amount: Optional[float] = None
    gateway_fee: Optional[float] = None
    services: List[str] = []
    selected_items: List[Dict[str, Any]] = []
    pricing_mode: Optional[str] = None  # "package" | "custom" | "base"
    booking_context: Optional[BookingContext] = BookingContext.SERVICE
    event_location: Optional[str] = None
    event_city: Optional[str] = None
    event_date: Optional[str] = None
    venue_type: Optional[str] = None
    event_location_lat: Optional[float] = None
    event_location_lng: Optional[float] = None
    event_location_notes: Optional[str] = None
    ai_context_address: Optional[Dict[str, Any]] = None


class OrderCreate(OrderBase):
    pass


class Order(OrderBase):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: OrderStatus = OrderStatus.PENDING
    payment_id: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class EventAddress(BaseModel):
    """Structured address for on-site services."""
    model_config = ConfigDict(extra="ignore")
    label: Optional[str] = None
    address_type: Optional[str] = AddressType.EVENT.value
    contact_name: Optional[str] = None
    contact_phone: Optional[str] = None
    line1: Optional[str] = None
    line2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    landmark: Optional[str] = None
    venue_type: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    map_pin: Optional[Dict[str, float]] = None
    notes: Optional[str] = None


class GroceryDeliveryAddress(BaseModel):
    model_config = ConfigDict(extra="ignore")
    label: Optional[str] = None
    address_type: Optional[str] = AddressType.DELIVERY.value
    name: str
    phone: str
    line1: str
    line2: Optional[str] = None
    city: str
    state: str
    postal_code: str
    landmark: Optional[str] = None
    instructions: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    is_default: bool = False
    zone: Optional[str] = None


class BookingStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    VENDOR_ACCEPTED = "vendor_accepted"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED_BY_USER = "cancelled_by_user"
    CANCELLED_BY_VENDOR = "cancelled_by_vendor"
    CANCELLED_BY_VENDOR_EMERGENCY = "cancelled_by_vendor_emergency"
    RESOLVED = "resolved"
    REFUNDED = "refunded"
    ESCALATED = "escalated"


class BookingItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    qty: int = 1
    unit_price: float = 0.0
    total_price: float = 0.0
    notes: Optional[str] = None


class AddOn(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    qty: int = 1
    price: float = 0.0


class Booking(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    vendor_id: Optional[str] = None
    event_id: Optional[str] = None
    package_id: Optional[str] = None
    items: List[BookingItem] = []
    add_ons: List[AddOn] = []
    booking_context: Optional[BookingContext] = BookingContext.SERVICE
    event_address: Optional[EventAddress] = None
    delivery_address: Optional[GroceryDeliveryAddress] = None
    event_city: Optional[str] = None
    venue_type: Optional[str] = None
    event_date: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    location: Optional[str] = None
    event_location_notes: Optional[str] = None
    ai_context_address: Optional[Dict[str, Any]] = None
    special_instructions: Optional[str] = None
    total_amount: float = 0.0
    advance_paid: float = 0.0
    payment_id: Optional[str] = None
    status: BookingStatus = BookingStatus.PENDING
    emergency_reason: Optional[str] = None
    emergency_notified_admin: bool = False
    replacement_vendor_id: Optional[str] = None
    replacement_suggestions: List[str] = []
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: Optional[datetime] = None


class PaymentBase(BaseModel):
    order_id: str
    user_id: str
    amount: float
    payment_method: str = "razorpay"


class PaymentCreate(PaymentBase):
    razorpay_order_id: Optional[str] = None


class Payment(PaymentBase):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: PaymentStatus = PaymentStatus.PENDING
    razorpay_order_id: Optional[str] = None
    razorpay_payment_id: Optional[str] = None
    razorpay_signature: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class LedgerStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    REFUNDED = "refunded"
    ADJUSTED = "adjusted"


class VendorLedgerEntry(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    vendor_id: str
    order_id: Optional[str] = None
    payout_id: Optional[str] = None
    source_type: str  # "service_order" | "grocery_order"
    gross_amount: float
    commission_percentage: float
    minimum_commission: float
    commission_amount: float
    net_amount: float
    gateway_fee: float = 0.0
    currency: str = "INR"
    status: LedgerStatus = LedgerStatus.CONFIRMED
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PayoutStatus(str, Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    REJECTED = "rejected"


class VendorPayoutRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    vendor_id: str
    amount: float
    status: PayoutStatus = PayoutStatus.PENDING
    requested_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    payout_date: Optional[datetime] = None
    admin_id: Optional[str] = None
    admin_note: Optional[str] = None


class AuditLog(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    action_type: str
    performed_by: "PerformedBy"
    entity_type: str
    entity_id: str
    old_value: Dict[str, Any] = {}
    new_value: Dict[str, Any] = {}
    performed_by_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PerformedBy(str, Enum):
    ADMIN = "admin"
    VENDOR = "vendor"
    SYSTEM = "system"


class ReviewBase(BaseModel):
    user_id: str
    vendor_id: str
    order_id: Optional[str] = None
    rating: int
    comment: Optional[str] = None


class ReviewCreate(ReviewBase):
    pass


class Review(ReviewBase):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    refresh_token: Optional[str] = None
    expires_in: Optional[int] = None
    user: User


# --- Admin / analytics ------------------------------------------------------
class VendorApprovalAction(BaseModel):
    action: str
    reason: Optional[str] = None


class VendorCommissionUpdate(BaseModel):
    commission_percentage: Optional[float] = None
    minimum_commission: Optional[float] = None


class AdminAnalytics(BaseModel):
    total_users: int
    total_vendors: int
    pending_vendor_approvals: int
    total_revenue: float
    monthly_bookings: List[Dict[str, Any]] = []
    category_demand: List[Dict[str, Any]] = []


class PricingRule(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    label: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    days_of_week: List[str] = []
    multiplier: Optional[float] = None
    flat_fee: Optional[float] = None


class PricingPreviewRequest(BaseModel):
    vendor_id: str
    event_date: Optional[str] = None
    base_amount: Optional[float] = None


class PricingPreviewResponse(BaseModel):
    vendor_id: str
    base_amount: float
    multiplier: float
    flat_fee: float
    total: float
    applied_rules: List[Dict[str, Any]] = []


class AdminActionType(str, Enum):
    VENDOR_APPROVE = "vendor_approve"
    VENDOR_REJECT = "vendor_reject"
    VENDOR_SUSPEND = "vendor_suspend"
    VENDOR_FEATURED = "vendor_featured"
    VENDOR_REQUEST_CHANGES = "vendor_request_changes"
    USER_BLOCKED = "user_blocked"
    USER_ACTIVATED = "user_activated"
    PAYMENT_REFUND = "payment_refund"
    DISPUTE_RESOLVED = "dispute_resolved"
    OTHER = "other"


class GroceryCatalogItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    vendor_id: str
    name: str
    category: Optional[str] = None
    unit: str = "kg"
    unit_price: float
    stock_qty: int = 0
    is_available: bool = True
    image_url: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: Optional[datetime] = None


class GroceryOrderStatus(str, Enum):
    PLACED = "placed"
    PACKED = "packed"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class GroceryOrderItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    item_id: str
    name: str
    qty: int = 1
    unit_price: float = 0.0
    unit: str = "item"
    total_price: float = 0.0


class GroceryOrderBase(BaseModel):
    user_id: str
    vendor_id: str
    items: List[GroceryOrderItem]
    delivery_address: GroceryDeliveryAddress
    delivery_eta: str
    total_amount: float
    commission_percentage: Optional[float] = None
    minimum_commission: Optional[float] = None
    commission_amount: Optional[float] = None
    vendor_payout_amount: Optional[float] = None
    gateway_fee: Optional[float] = None
    booking_context: Optional[BookingContext] = BookingContext.GROCERY
    serviceability_warning: Optional[str] = None
    delivery_zone: Optional[str] = None
    ai_context_address: Optional[Dict[str, Any]] = None


class GroceryOrderCreate(GroceryOrderBase):
    pass


class GroceryOrder(GroceryOrderBase):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: GroceryOrderStatus = GroceryOrderStatus.PLACED
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: Optional[datetime] = None


class ServiceItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    vendor_id: str
    category_id: str
    name: str
    description: Optional[str] = None
    unit_price: float
    unit: str = "item"
    service_category: Optional[str] = None
    is_available: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ServiceDefinition(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    vendor_id: str
    category_id: str
    service_items: List[ServiceItem] = []
    availability_start_date: Optional[str] = None
    availability_end_date: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: Optional[datetime] = None


class AdminAuditLog(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    admin_id: str
    action_type: AdminActionType
    target_type: str
    target_id: str
    details: Dict[str, Any] = {}
    reason: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    ip_address: Optional[str] = None
    success: bool = True
