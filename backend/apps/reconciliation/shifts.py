from apps.accounts.access import can
from apps.ledger.posting import PostingError, fields, label, money

from .models import MoneyAccount, Shift, ShiftClose, ShiftSignoff
from .services import expected_cash, lookup


def open_shift(context, data):
    fields(data, ["account_id", "opening_cash"])
    account = lookup(MoneyAccount, context["business"], data["account_id"], "account")
    if account.method != "cash":
        raise PostingError("Select a physical cash account.")
    active = Shift.objects.filter(business=context["business"], is_open=True)
    if active.filter(actor=context["actor"]).exists() or active.filter(account=account).exists():
        raise PostingError("This cashier or till already has an active shift.", 409)
    shift = Shift.objects.create(**context, account=account, opening_cash=money(data["opening_cash"], "opening cash", True),
                                 opening_expected=expected_cash(account))
    return shift.id


def close_shift(context, data):
    fields(data, ["shift_id", "physical_cash"])
    shift = lookup(Shift, context["business"], data["shift_id"], "shift")
    if shift.actor_id != context["actor"].pk and not can(context["actor"], "reconcile"):
        raise PostingError("You may only close your own shift.", 403)
    if not shift.is_open:
        raise PostingError("The shift is already closed.", 409)
    expected = shift.opening_cash + expected_cash(shift.account) - shift.opening_expected
    result = ShiftClose.objects.create(**context, shift=shift, expected=expected, physical=money(data["physical_cash"], "physical cash", True))
    shift.is_open = False
    shift.save(update_fields=["is_open"])
    return result.pk


def signoff(context, data):
    fields(data, ["shift_id", "note"])
    shift = lookup(Shift, context["business"], data["shift_id"], "shift")
    if shift.is_open or ShiftSignoff.objects.filter(shift=shift).exists():
        raise PostingError("Select a closed shift awaiting review.", 409)
    if shift.actor_id == context["actor"].pk:
        raise PostingError("A separate authorised user must review this shift.", 403)
    return ShiftSignoff.objects.create(**context, shift=shift, note=label(data["note"], "review note", 240)).pk
