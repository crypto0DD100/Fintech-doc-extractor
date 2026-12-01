"""Business rule checks. The LLM extracts, these rules decide if a human must review."""
from datetime import date

from .schema import FinancialDocument

MOROCCO_VAT_RATES = {0, 7, 10, 14, 20}
TOLERANCE = 0.05  # MAD, absorbs rounding on printed amounts


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= TOLERANCE


def check_document(doc: FinancialDocument, today: date | None = None) -> list[str]:
    today = today or date.today()
    issues: list[str] = []

    for field in ("merchant_name", "date", "total_ttc"):
        if getattr(doc, field) is None:
            issues.append(f"missing_{field}")

    if doc.line_items:
        items_sum = round(sum(i.total for i in doc.line_items), 2)
        base = doc.subtotal_ht if doc.subtotal_ht is not None else doc.total_ttc
        if base is not None and not _close(items_sum, base):
            issues.append(f"line_items_sum_mismatch ({items_sum} vs {base})")
        for i in doc.line_items:
            if i.unit_price is not None and not _close(i.quantity * i.unit_price, i.total):
                issues.append(f"line_total_mismatch ({i.description})")

    if None not in (doc.subtotal_ht, doc.vat_amount, doc.total_ttc):
        if not _close(doc.subtotal_ht + doc.vat_amount, doc.total_ttc):
            issues.append("ht_plus_vat_not_equal_ttc")

    if doc.vat_rate is not None:
        if doc.vat_rate not in MOROCCO_VAT_RATES:
            issues.append(f"unusual_vat_rate ({doc.vat_rate})")
        elif None not in (doc.subtotal_ht, doc.vat_amount):
            if not _close(doc.subtotal_ht * doc.vat_rate / 100, doc.vat_amount):
                issues.append("vat_amount_mismatch")

    if doc.date is not None and doc.date > today:
        issues.append("date_in_future")

    if doc.merchant_ice is not None:
        ice = doc.merchant_ice.replace(" ", "")
        if not (ice.isdigit() and len(ice) == 15):
            issues.append("invalid_ice_format")

    if doc.total_ttc is not None and doc.total_ttc <= 0:
        issues.append("non_positive_total")

    return issues
