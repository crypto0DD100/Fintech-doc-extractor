"""Data model for extracted financial documents (receipts and invoices)."""
from datetime import date as Date
from typing import Literal

from pydantic import BaseModel, Field


class LineItem(BaseModel):
    description: str
    quantity: float = 1
    unit_price: float | None = None
    total: float = Field(description="Line total as printed on the document")


class FinancialDocument(BaseModel):
    document_type: Literal["receipt", "invoice", "other"]
    merchant_name: str | None = None
    merchant_ice: str | None = Field(
        None, description="Moroccan ICE company identifier (15 digits), if printed"
    )
    document_number: str | None = None
    date: Date | None = Field(None, description="Document date in ISO format YYYY-MM-DD")
    currency: str = Field("MAD", description="ISO 4217 code, MAD for dirhams")
    line_items: list[LineItem] = Field(default_factory=list)
    subtotal_ht: float | None = Field(None, description="Total before VAT (HT)")
    vat_rate: float | None = Field(None, description="VAT rate in percent, e.g. 20")
    vat_amount: float | None = None
    total_ttc: float | None = Field(None, description="Total including VAT (TTC)")
    payment_method: Literal["cash", "card", "wallet", "other"] | None = Field(
        None, description="Payment category: Especes = cash, Carte bancaire = card, Wallet mobile = wallet"
    )


class ExtractionResult(BaseModel):
    file: str
    mode: Literal["ocr", "vision"]
    document: FinancialDocument | None
    issues: list[str]
    status: Literal["auto_approved", "needs_review", "failed"]
    ocr_confidence: float | None = None
    latency_ms: int
    input_tokens: int = 0
    output_tokens: int = 0
