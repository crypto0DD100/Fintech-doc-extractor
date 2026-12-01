"""Generate synthetic Moroccan receipts and invoices with ground truth labels.

All merchants and numbers are fictional. Some images are degraded (blur, rotation, noise)
to mimic phone photos, and one document has a deliberate arithmetic error so the
validation layer can be tested.

Usage: python -m scripts.generate_samples --n 12 --out data/samples
"""
import argparse
import json
import random
from datetime import date, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# Monospace fonts to try, Linux first then Windows (Consolas, Courier New)
FONT_CANDIDATES = [
    ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"),
    ("C:/Windows/Fonts/consola.ttf", "C:/Windows/Fonts/consolab.ttf"),
    ("C:/Windows/Fonts/cour.ttf", "C:/Windows/Fonts/courbd.ttf"),
]


def load_fonts(size: int, bold_size: int):
    for regular, bold in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(regular, size), ImageFont.truetype(bold, bold_size)
        except OSError:
            continue
    raise OSError("No monospace font found, add one to FONT_CANDIDATES")

MERCHANTS = [
    "Epicerie Al Amal", "Cafe Atlas", "Pharmacie Anfa Centre", "Station Oasis",
    "Librairie Le Savoir", "Boulangerie Dar Khobz", "Tech Store Maarif", "Restaurant Zellige",
]
PRODUCTS = [
    ("Lait 1L", 7.5), ("Pain complet", 4.0), ("The vert 200g", 18.0), ("Cafe creme", 15.0),
    ("Cahier A4", 12.0), ("Stylo bleu", 3.5), ("Cable USB-C", 79.0), ("Eau 1.5L", 6.0),
    ("Huile olive 1L", 85.0), ("Jus orange", 12.0), ("Tajine poulet", 65.0), ("Sucre 1kg", 9.5),
]
PAYMENTS = ["Especes", "Carte bancaire", "Wallet mobile"]
PAYMENT_CATEGORY = {"Especes": "cash", "Carte bancaire": "card", "Wallet mobile": "wallet"}
PAYMENT_LABEL = {v: k for k, v in PAYMENT_CATEGORY.items()}


def make_doc(rng: random.Random, idx: int) -> dict:
    doc_type = "invoice" if idx % 3 == 0 else "receipt"
    items = []
    for name, price in rng.sample(PRODUCTS, rng.randint(2, 5)):
        qty = rng.randint(1, 4)
        items.append({"description": name, "quantity": qty, "unit_price": price,
                      "total": round(qty * price, 2)})
    subtotal = round(sum(i["total"] for i in items), 2)
    vat_rate = 20 if doc_type == "invoice" else rng.choice([10, 20])
    vat = round(subtotal * vat_rate / 100, 2)
    return {
        "document_type": doc_type,
        "merchant_name": rng.choice(MERCHANTS),
        "merchant_ice": "".join(str(rng.randint(0, 9)) for _ in range(15)),
        "document_number": f"{'FA' if doc_type == 'invoice' else 'TK'}-{2026}{rng.randint(1000, 9999)}",
        "date": (date(2026, 1, 1) + timedelta(days=rng.randint(0, 300))).isoformat(),
        "currency": "MAD",
        "line_items": items,
        "subtotal_ht": subtotal,
        "vat_rate": vat_rate,
        "vat_amount": vat,
        "total_ttc": round(subtotal + vat, 2),
        "payment_method": rng.choice(PAYMENTS),
        "payment_method": PAYMENT_CATEGORY[rng.choice(PAYMENTS)],
    }


def fmt(x: float) -> str:
    return f"{x:,.2f}".replace(",", " ").replace(".", ",") + " DH"


def render(doc: dict, printed_total: float) -> Image.Image:
    font, bold = load_fonts(22, 26)
    lines = [
        (doc["merchant_name"].upper(), bold),
        (f"ICE : {doc['merchant_ice']}", font),
        ("FACTURE" if doc["document_type"] == "invoice" else "TICKET DE CAISSE", bold),
        (f"N° {doc['document_number']}", font),
        (f"Date : {date.fromisoformat(doc['date']).strftime('%d/%m/%Y')}", font),
        ("-" * 42, font),
    ]
    for i in doc["line_items"]:
        lines.append((f"{i['description'][:18]:<18} {i['quantity']} x {i['unit_price']:>6.2f}", font))
        lines.append((f"{'':>26}{fmt(i['total'])}", font))
    lines += [
        ("-" * 42, font),
        (f"Total HT   : {fmt(doc['subtotal_ht'])}", font),
        (f"TVA {doc['vat_rate']}%    : {fmt(doc['vat_amount'])}", font),
        (f"TOTAL TTC  : {fmt(printed_total)}", bold),
        (f"Paiement : {PAYMENT_LABEL[doc['payment_method']]}", font),
        ("Merci de votre visite", font),
    ]
    img = Image.new("L", (640, 60 + 34 * len(lines)), 255)
    draw = ImageDraw.Draw(img)
    y = 30
    for text, f in lines:
        draw.text((30, y), text, font=f, fill=0)
        y += 34
    return img


def degrade(img: Image.Image, rng: random.Random) -> Image.Image:
    img = img.rotate(rng.uniform(-3, 3), expand=True, fillcolor=255)
    img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.6, 1.2)))
    px = img.load()
    for _ in range(img.width * img.height // 60):  # salt and pepper noise
        px[rng.randrange(img.width), rng.randrange(img.height)] = rng.choice([0, 255])
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=12)
    ap.add_argument("--out", default="data/samples")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    rng = random.Random(args.seed)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for idx in range(args.n):
        doc = make_doc(rng, idx)
        printed_total = doc["total_ttc"]
        expected_status = "auto_approved"
        if idx == args.n - 1:  # deliberate error: printed total is wrong
            printed_total = round(doc["total_ttc"] + 10, 2)
            doc["total_ttc"] = printed_total  # ground truth = what is printed
            expected_status = "needs_review"
        img = render(doc, printed_total)
        if idx % 2 == 1:
            img = degrade(img, rng)
        name = f"doc_{idx:02d}"
        img.save(out / f"{name}.png")
        (out / f"{name}.json").write_text(json.dumps(
            {"expected_status": expected_status, "document": doc}, indent=2, ensure_ascii=False))
    print(f"Wrote {args.n} documents to {out}")


if __name__ == "__main__":
    main()
