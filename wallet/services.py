from django.db import transaction
from .models import Wallet, WalletTransaction


class InsufficientFunds(Exception):
    pass


def get_or_create_wallet(user) -> Wallet:
    wallet, _ = Wallet.objects.get_or_create(user=user)
    return wallet


def credit(user, amount: int, *, reason: str, idempotency_key: str, reference_id: str = "") -> WalletTransaction:
    if amount <= 0:
        raise ValueError("Credit amount must be positive.")

    with transaction.atomic():
        existing = WalletTransaction.objects.filter(idempotency_key=idempotency_key).first()
        if existing:
            return existing

        wallet, _ = Wallet.objects.select_for_update().get_or_create(user=user)
        wallet.balance += amount
        wallet.save(update_fields=["balance", "updated_at"])

        return WalletTransaction.objects.create(
            wallet=wallet,
            kind=WalletTransaction.Kind.CREDIT,
            amount=amount,
            reason=reason,
            reference_id=str(reference_id),
            idempotency_key=idempotency_key,
            balance_after=wallet.balance,
        )


def debit(user, amount: int, *, reason: str, idempotency_key: str, reference_id: str = "") -> WalletTransaction:
    if amount <= 0:
        raise ValueError("Debit amount must be positive.")

    with transaction.atomic():
        existing = WalletTransaction.objects.filter(idempotency_key=idempotency_key).first()
        if existing:
            return existing

        wallet, _ = Wallet.objects.select_for_update().get_or_create(user=user)
        if wallet.balance < amount:
            raise InsufficientFunds("Not enough points.")

        wallet.balance -= amount
        wallet.save(update_fields=["balance", "updated_at"])

        return WalletTransaction.objects.create(
            wallet=wallet,
            kind=WalletTransaction.Kind.DEBIT,
            amount=amount,
            reason=reason,
            reference_id=str(reference_id),
            idempotency_key=idempotency_key,
            balance_after=wallet.balance,
        )