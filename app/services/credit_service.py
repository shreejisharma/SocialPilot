"""Credits: atomic spend (never goes negative), ledger, purchases. Unlimited accounts skip the check."""
from __future__ import annotations

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.billing_plans import PLANS
from app.config import settings
from app.core.auth import hash_password, verify_password
from app.models import CreditTxn, User


class InsufficientCredits(Exception):
    pass


def register(db: Session, email: str, password: str) -> User:
    email = email.strip().lower()
    if db.query(User).filter_by(email=email).first():
        raise ValueError("Email already registered")
    u = User(email=email, password_hash=hash_password(password), credits=settings.signup_credits)
    db.add(u)
    db.flush()
    db.add(CreditTxn(user_id=u.id, delta=settings.signup_credits, reason="signup_bonus"))
    db.commit()
    db.refresh(u)
    return u


def authenticate(db: Session, email: str, password: str) -> User | None:
    u = db.query(User).filter_by(email=email.strip().lower()).first()
    return u if u and verify_password(password, u.password_hash) else None


def spend(db: Session, user: User, amount: int, reason: str, ref: str | None = None) -> None:
    """Atomic: the UPDATE only matches if enough credits remain, so parallel requests cannot overspend."""
    if user.unlimited:
        db.add(CreditTxn(user_id=user.id, delta=0, reason=reason + "_unlimited", ref=ref))
        return
    res = db.execute(update(User).where(User.id == user.id, User.credits >= amount)
                     .values(credits=User.credits - amount))
    if res.rowcount != 1:
        db.rollback()
        raise InsufficientCredits(f"Need {amount} credits; you have {user.credits}. Please buy a pack.")
    db.add(CreditTxn(user_id=user.id, delta=-amount, reason=reason, ref=ref))
    db.flush()
    db.refresh(user)


def refund(db: Session, user: User, amount: int, reason: str, ref: str | None = None) -> None:
    if user.unlimited:
        return
    db.execute(update(User).where(User.id == user.id).values(credits=User.credits + amount))
    db.add(CreditTxn(user_id=user.id, delta=amount, reason=reason, ref=ref))
    db.flush()
    db.refresh(user)


def grant_plan(db: Session, user: User, plan_id: str, payment_ref: str) -> User:
    """Call ONLY after a verified payment (webhook). Idempotent on payment_ref."""
    plan = PLANS[plan_id]
    if db.query(CreditTxn).filter_by(user_id=user.id, ref=payment_ref, reason="purchase").first():
        return user
    if plan["unlimited"]:
        user.unlimited = True
    else:
        db.execute(update(User).where(User.id == user.id).values(credits=User.credits + plan["credits"]))
    db.add(CreditTxn(user_id=user.id, delta=plan["credits"], reason="purchase", ref=payment_ref))
    db.commit()
    db.refresh(user)
    return user
