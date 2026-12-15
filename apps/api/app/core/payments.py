"""Which payment methods buyers are offered for a new order."""

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.models.order import PaymentMethod


def cod_offered() -> bool:
    return get_settings().cod_enabled


def default_method() -> PaymentMethod:
    """The method assumed when a request names none."""
    return PaymentMethod.cod if cod_offered() else PaymentMethod.bank_transfer


def ensure_offered(method: PaymentMethod) -> None:
    """Refuse cash on delivery for new orders while it is switched off.

    Orders already placed with it keep working: this is only checked at quote and checkout.
    """
    if method == PaymentMethod.cod and not cod_offered():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cash on delivery isn't available; please pay by bank transfer",
        )
