from datetime import datetime, timezone

import pytest

from models import BookingStatus, UserRole


pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def _seed_vendor(db, vendor_id: str, user_id: str, status: str = "approved"):
    await db.vendors.insert_one(
        {
            "id": vendor_id,
            "user_id": user_id,
            "business_name": "Test Vendor",
            "category_id": "photography",
            "vendor_type": "service_vendor",
            "city": "Mumbai",
            "status": status,
            "commission_percentage": 10.0,
            "minimum_commission": 0.0,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )


async def test_booking_create_flow(client, app_with_overrides):
    db = app_with_overrides["db"]
    await _seed_vendor(db, vendor_id="vendor-1", user_id="vendor-user-1")

    payload = {
        "user_id": "ignored-by-server",
        "vendor_id": "vendor-1",
        "event_date": "2026-04-01",
        "event_city": "Mumbai",
        "location": "Mumbai",
        "items": [],
        "total_amount": 1500,
    }

    response = await client.post("/api/bookings", json=payload)
    assert response.status_code == 200, response.text

    body = response.json()
    assert body["vendor_id"] == "vendor-1"
    assert body["user_id"] == "user-1"
    assert body["status"] == BookingStatus.PENDING


async def test_booking_cancel_flow(client, app_with_overrides):
    db = app_with_overrides["db"]
    await db.bookings.insert_one(
        {
            "id": "booking-cancel-1",
            "user_id": "user-1",
            "vendor_id": "vendor-1",
            "status": BookingStatus.PENDING,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "total_amount": 900,
        }
    )

    response = await client.put("/api/bookings/booking-cancel-1/status", json=BookingStatus.CANCELLED_BY_USER)
    assert response.status_code == 200, response.text
    assert response.json() == {"message": "Status updated", "status": BookingStatus.CANCELLED_BY_USER}

    updated = await db.bookings.find_one({"id": "booking-cancel-1"}, {"_id": 0})
    assert updated["status"] == BookingStatus.CANCELLED_BY_USER


async def test_payment_success_flow(client, app_with_overrides):
    db = app_with_overrides["db"]
    await db.users.insert_one(
        {
            "id": "user-1",
            "email": "user1@test.com",
            "name": "User One",
            "role": "user",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    await _seed_vendor(db, vendor_id="vendor-1", user_id="vendor-user-1")
    await db.orders.insert_one(
        {
            "id": "order-1",
            "user_id": "user-1",
            "vendor_id": "vendor-1",
            "event_id": "event-1",
            "total_amount": 1200.0,
            "status": "pending",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )

    create_order_resp = await client.post("/api/payments/create-order", params={"order_id": "order-1"})
    assert create_order_resp.status_code == 200, create_order_resp.text
    create_payload = create_order_resp.json()
    assert "razorpay_order_id" in create_payload

    verify_resp = await client.post(
        "/api/payments/verify",
        data={
            "razorpay_order_id": create_payload["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_1",
            "razorpay_signature": "valid_signature",
            "order_id": "order-1",
        },
    )
    assert verify_resp.status_code == 200, verify_resp.text
    assert verify_resp.json() == {"status": "success", "message": "Payment verified successfully"}

    payment_doc = await db.payments.find_one({"order_id": "order-1"}, {"_id": 0})
    assert payment_doc is not None

    order_doc = await db.orders.find_one({"id": "order-1"}, {"_id": 0})
    assert order_doc["status"] == "confirmed"
    assert order_doc.get("payment_id")


async def test_admin_vendor_approval_flow(client, app_with_overrides):
    db = app_with_overrides["db"]
    app_with_overrides["auth_state"]["user"] = {
        "sub": "admin-1",
        "role": UserRole.ADMIN,
        "email": "admin@test.com",
    }

    await db.users.insert_one(
        {
            "id": "vendor-owner-1",
            "email": "vendor-owner@test.com",
            "name": "Vendor Owner",
            "role": "vendor",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    await _seed_vendor(db, vendor_id="vendor-approve-1", user_id="vendor-owner-1", status="pending")

    response = await client.put(
        "/api/admin/vendors/vendor-approve-1/approve",
        json={"action": "approve", "reason": None},
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "approved"

    vendor_doc = await db.vendors.find_one({"id": "vendor-approve-1"}, {"_id": 0})
    assert vendor_doc["status"] == "approved"
