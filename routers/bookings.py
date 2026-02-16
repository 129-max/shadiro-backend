"""Booking router - Phase 3 core booking endpoints."""
from typing import Optional

from fastapi import APIRouter, Body, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from api.deps import get_db
from auth import get_current_user, require_role
from models import Booking, BookingStatus, UserRole
from modules.bookings.repository import BookingRepository
from modules.bookings.service import BookingService

router = APIRouter(prefix="/api", tags=["bookings"])


def get_booking_service(db: AsyncIOMotorDatabase = Depends(get_db)) -> BookingService:
    return BookingService(BookingRepository(db))


@router.post("/bookings")
async def create_booking(
    booking: Booking,
    current_user: dict = Depends(get_current_user),
    booking_service: BookingService = Depends(get_booking_service),
):
    return await booking_service.create_booking(booking, current_user)


@router.get("/bookings/{booking_id}")
async def get_booking(
    booking_id: str,
    current_user: dict = Depends(get_current_user),
    booking_service: BookingService = Depends(get_booking_service),
):
    return await booking_service.get_booking_for_user(booking_id, current_user)


@router.get("/bookings")
async def list_bookings(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: Optional[str] = None,
    current_user: dict = Depends(get_current_user),
    booking_service: BookingService = Depends(get_booking_service),
):
    return await booking_service.list_bookings_for_user(
        current_user=current_user,
        skip=skip,
        limit=limit,
        status=status,
    )


@router.put("/bookings/{booking_id}/vendor-action")
async def vendor_action(
    booking_id: str,
    action: str = Body(...),
    reason: Optional[str] = Body(None),
    current_user: dict = Depends(require_role([UserRole.VENDOR])),
    booking_service: BookingService = Depends(get_booking_service),
):
    return await booking_service.vendor_action(
        booking_id=booking_id,
        action=action,
        reason=reason,
        current_user=current_user,
    )


@router.put("/bookings/{booking_id}/cancel-emergency")
async def vendor_emergency_cancel(
    booking_id: str,
    payload: dict = Body(...),
    current_user: dict = Depends(require_role([UserRole.VENDOR])),
    booking_service: BookingService = Depends(get_booking_service),
):
    return await booking_service.vendor_emergency_cancel(
        booking_id=booking_id,
        payload=payload,
        current_user=current_user,
    )


@router.get("/bookings/emergencies/list")
async def get_emergency_bookings(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: dict = Depends(require_role([UserRole.ADMIN])),
    booking_service: BookingService = Depends(get_booking_service),
):
    _ = current_user
    return await booking_service.get_emergency_bookings(skip=skip, limit=limit)


@router.put("/bookings/{booking_id}/approve-replacement")
async def approve_emergency_replacement(
    booking_id: str,
    current_user: dict = Depends(require_role([UserRole.ADMIN])),
    booking_service: BookingService = Depends(get_booking_service),
):
    return await booking_service.approve_emergency_replacement(
        booking_id=booking_id,
        current_user=current_user,
    )


@router.put("/bookings/{booking_id}/initiate-refund")
async def initiate_refund(
    booking_id: str,
    current_user: dict = Depends(require_role([UserRole.ADMIN])),
    booking_service: BookingService = Depends(get_booking_service),
):
    return await booking_service.initiate_refund(
        booking_id=booking_id,
        current_user=current_user,
    )


@router.put("/bookings/{booking_id}/escalate")
async def escalate_emergency(
    booking_id: str,
    reason: str = Body(...),
    current_user: dict = Depends(require_role([UserRole.ADMIN])),
    booking_service: BookingService = Depends(get_booking_service),
):
    return await booking_service.escalate_emergency(
        booking_id=booking_id,
        reason=reason,
        current_user=current_user,
    )


@router.put("/bookings/{booking_id}/status")
async def update_booking_status(
    booking_id: str,
    new_status: BookingStatus = Body(...),
    current_user: dict = Depends(get_current_user),
    booking_service: BookingService = Depends(get_booking_service),
):
    return await booking_service.update_booking_status(
        booking_id=booking_id,
        new_status=new_status,
        current_user=current_user,
    )
