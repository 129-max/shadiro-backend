"""Admin panel API router - requires ADMIN role."""
from typing import List, Optional

from fastapi import APIRouter, Body, Depends, Query, Request
from motor.motor_asyncio import AsyncIOMotorDatabase

from api.deps import get_db, get_razorpay_client
from auth import require_role
from models import UserRole, VendorApprovalAction, VendorCommissionUpdate
from modules.admin import AdminRepository, AdminService

router = APIRouter(prefix="/api/admin", tags=["admin"])


def require_admin(current_user: dict = Depends(require_role([UserRole.ADMIN]))):
    return current_user


def get_admin_service(
    db: AsyncIOMotorDatabase = Depends(get_db),
    razorpay_client=Depends(get_razorpay_client),
) -> AdminService:
    return AdminService(AdminRepository(db), razorpay_client=razorpay_client)


@router.get("/analytics")
async def get_admin_analytics(
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.get_admin_analytics()


@router.get("/pricing/insights")
async def admin_pricing_insights(
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.get_pricing_insights()


@router.get("/users", response_model=List[dict])
async def admin_list_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    search: Optional[str] = None,
    role: Optional[str] = None,
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.list_users(skip=skip, limit=limit, search=search, role=role)


@router.get("/vendors", response_model=List[dict])
async def admin_list_vendors(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: Optional[str] = None,
    category_id: Optional[str] = None,
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.list_vendors(skip=skip, limit=limit, status=status, category_id=category_id)


@router.put("/vendors/{vendor_id}/commission")
async def admin_update_vendor_commission(
    vendor_id: str,
    payload: VendorCommissionUpdate,
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.update_vendor_commission(vendor_id=vendor_id, payload=payload, current_user=current_user)


@router.get("/earnings/categories")
async def admin_platform_earnings_by_category(
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.platform_earnings_by_category()


@router.get("/payouts/pending")
async def admin_pending_payouts(
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.pending_payouts()


@router.get("/payouts/requests", response_model=List[dict])
async def admin_list_payout_requests(
    skip: int = Query(0, ge=0),
    limit: int = Query(500, ge=1, le=1000),
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.list_payout_requests(skip=skip, limit=limit)


@router.post("/payouts/{payout_id}/approve", response_model=dict)
async def admin_approve_payout(
    payout_id: str,
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.approve_payout(payout_id=payout_id, current_user=current_user)


@router.post("/payouts/{payout_id}/reject", response_model=dict)
async def admin_reject_payout(
    payout_id: str,
    payload: dict = Body(None),
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.reject_payout(payout_id=payout_id, payload=payload, current_user=current_user)


@router.post("/settlements/generate", response_model=dict)
async def admin_generate_settlement(
    payload: dict = Body(...),
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.generate_settlement(payload=payload, current_user=current_user)


@router.post("/settlements/{settlement_id}/pay", response_model=dict)
async def admin_pay_settlement(
    settlement_id: str,
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.pay_settlement(settlement_id=settlement_id, current_user=current_user)


@router.put("/vendors/{vendor_id}/approve")
async def admin_approve_vendor(
    vendor_id: str,
    action: VendorApprovalAction,
    current_user: dict = Depends(require_admin),
    request: Request = None,
    service: AdminService = Depends(get_admin_service),
):
    client_ip = request.client.host if request and request.client else None
    return await service.approve_vendor(
        vendor_id=vendor_id,
        action=action,
        current_user=current_user,
        client_ip=client_ip,
    )


@router.put("/vendors/{vendor_id}/featured")
async def admin_toggle_featured(
    vendor_id: str,
    featured: bool = Query(..., description="Set featured status"),
    current_user: dict = Depends(require_admin),
    request: Request = None,
    service: AdminService = Depends(get_admin_service),
):
    client_ip = request.client.host if request and request.client else None
    return await service.toggle_featured(
        vendor_id=vendor_id,
        featured=featured,
        current_user=current_user,
        client_ip=client_ip,
    )


@router.put("/vendors/{vendor_id}/verify")
async def admin_verify_vendor(
    vendor_id: str,
    current_user: dict = Depends(require_admin),
    request: Request = None,
    service: AdminService = Depends(get_admin_service),
):
    return await service.verify_vendor(vendor_id=vendor_id, current_user=current_user)


@router.get("/bookings")
async def admin_list_bookings(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: Optional[str] = None,
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.list_bookings(skip=skip, limit=limit, status=status)


@router.get("/payments")
async def admin_list_payments(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.list_payments(skip=skip, limit=limit)


@router.put("/users/{user_id}/block")
async def admin_block_user(
    user_id: str,
    reason: str = Query(...),
    current_user: dict = Depends(require_admin),
    request: Request = None,
    service: AdminService = Depends(get_admin_service),
):
    client_ip = request.client.host if request and request.client else None
    return await service.block_user(
        user_id=user_id,
        reason=reason,
        current_user=current_user,
        client_ip=client_ip,
    )


@router.put("/users/{user_id}/activate")
async def admin_activate_user(
    user_id: str,
    current_user: dict = Depends(require_admin),
    request: Request = None,
    service: AdminService = Depends(get_admin_service),
):
    client_ip = request.client.host if request and request.client else None
    return await service.activate_user(user_id=user_id, current_user=current_user, client_ip=client_ip)


@router.get("/audit-logs", response_model=List[dict])
async def admin_get_audit_logs(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    admin_id: Optional[str] = None,
    action_type: Optional[str] = None,
    target_type: Optional[str] = None,
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.get_admin_audit_logs(
        skip=skip,
        limit=limit,
        admin_id=admin_id,
        action_type=action_type,
        target_type=target_type,
    )


@router.get("/platform-audit-logs", response_model=List[dict])
async def admin_get_platform_audit_logs(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    action_type: Optional[str] = None,
    entity_type: Optional[str] = None,
    performed_by: Optional[str] = None,
    entity_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.get_platform_audit_logs(
        skip=skip,
        limit=limit,
        action_type=action_type,
        entity_type=entity_type,
        performed_by=performed_by,
        entity_id=entity_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/vendors/{vendor_id}/stats")
async def admin_get_vendor_stats(
    vendor_id: str,
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.get_vendor_stats(vendor_id=vendor_id)


@router.get("/vendors/reliability-report")
async def admin_vendors_reliability_report(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return await service.vendors_reliability_report(skip=skip, limit=limit)


@router.post("/payments/{payment_id}/refund")
async def admin_refund_payment(
    payment_id: str,
    reason: str = Query(...),
    current_user: dict = Depends(require_admin),
    request: Request = None,
    service: AdminService = Depends(get_admin_service),
):
    client_ip = request.client.host if request and request.client else None
    return await service.refund_payment(
        payment_id=payment_id,
        reason=reason,
        current_user=current_user,
        client_ip=client_ip,
    )
