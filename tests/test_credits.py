import pytest

from app.core.database import SessionLocal, init_db
from app.services import credit_service as cr


def test_signup_spend_and_block():
    init_db()
    db = SessionLocal()
    u = cr.register(db, "t1@example.com", "password123")
    assert u.credits == 30
    for _ in range(3):
        cr.spend(db, u, 10, "poster_create")
    db.commit()
    assert u.credits == 0
    with pytest.raises(cr.InsufficientCredits):
        cr.spend(db, u, 10, "poster_create")


def test_unlimited_never_blocks():
    init_db()
    db = SessionLocal()
    u = cr.register(db, "t2@example.com", "password123")
    cr.grant_plan(db, u, "unlimited", "pay_1")
    for _ in range(10):
        cr.spend(db, u, 10, "poster_create")
    assert u.unlimited
