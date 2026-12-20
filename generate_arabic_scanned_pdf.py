#!/usr/bin/env python3
"""
Generate a 10-page PDF of fake "scanned" Arabic table documents
(payroll, inventory, sales, attendance, invoices, ...).

Install:
    pip install pillow numpy opencv-python-headless img2pdf

Pillow must be built with Raqm (needed for correct Arabic shaping / RTL).
Most pip wheels of Pillow include it on Linux/macOS/Windows. Check with:
    python -c "from PIL import features; print(features.check('raqm'))"

Usage:
    python generate_arabic_scanned_pdf.py                 # same output every time (seed 7)
    python generate_arabic_scanned_pdf.py --random        # new random data every run
    python generate_arabic_scanned_pdf.py --seed 123      # reproducible, different data
    python generate_arabic_scanned_pdf.py -o my.pdf       # custom output name
    python generate_arabic_scanned_pdf.py --clean         # no scan effect (crisp pages)
    python generate_arabic_scanned_pdf.py --font /path/to/arabic_font.ttf
"""
import argparse
import os
import random
import sys

import cv2
import img2pdf
import numpy as np
from PIL import Image, ImageDraw, ImageFont, features

W, H = 1240, 1754  # A4 at 150 dpi

# ---------------------------------------------------------------- fonts
FONT_CANDIDATES = [
    # (regular, bold)
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/dejavu/DejaVuSans.ttf",
     "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/TTF/DejaVuSans.ttf",
     "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("C:/Windows/Fonts/tahoma.ttf", "C:/Windows/Fonts/tahomabd.ttf"),
    ("/Library/Fonts/Arial.ttf", "/Library/Fonts/Arial Bold.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf",
     "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
]
FONT_REG = FONT_BOLD = None


def pick_fonts(custom=None):
    global FONT_REG, FONT_BOLD
    if custom:
        FONT_REG = FONT_BOLD = custom
        return
    for reg, bold in FONT_CANDIDATES:
        if os.path.exists(reg):
            FONT_REG = reg
            FONT_BOLD = bold if os.path.exists(bold) else reg
            return
    sys.exit("No Arabic-capable font found. Pass one with --font /path/to/font.ttf")


def F(size, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)


def ar(t):
    # Pillow + Raqm does shaping and RTL itself, so text is passed through as-is.
    return str(t)


# ---------------------------------------------------------------- data pools
FIRST = ["محمد", "أحمد", "خالد", "عمر", "يوسف", "إبراهيم", "سامي", "ليث", "فادي",
         "طارق", "هاني", "زياد", "ماجد", "نور", "سارة", "ليلى", "هدى", "رنا", "دانة", "مريم"]
LAST = ["الخطيب", "النجار", "العلي", "الحداد", "المصري", "القاسم", "الزعبي", "العمري",
        "الشريف", "الرفاعي", "الطراونة", "الحسن"]
CITIES = ["عمّان", "إربد", "الزرقاء", "العقبة", "السلط", "مادبا", "الكرك", "جرش"]
ITEMS = ["أرز بسمتي", "سكر أبيض", "زيت زيتون", "طحين", "شاي أخضر", "قهوة عربية",
         "حليب مجفف", "معكرونة", "عدس أحمر", "حمص حب", "تمر مجدول", "لبنة",
         "جبنة بيضاء", "زعتر", "سمنة نباتية", "صابون سائل", "منظف أرضيات",
         "مناديل ورقية", "ورق A4", "أقلام حبر"]
DEPTS = ["المحاسبة", "المبيعات", "المشتريات", "المستودعات", "الموارد البشرية",
         "تقنية المعلومات", "الصيانة", "الإدارة"]
MONTHS = ["كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران", "تموز", "آب",
          "أيلول", "تشرين الأول", "تشرين الثاني", "كانون الأول"]
DAYS = ["الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس"]
SUPPLIERS = ["شركة الأفق", "مؤسسة الرواد", "مصنع البركة", "شركة المدار",
             "مؤسسة السلام", "شركة الواحة"]
EXPENSE_CATS = ["الإيجار", "الكهرباء والماء", "الاتصالات", "الرواتب", "المواصلات",
                "القرطاسية", "الصيانة", "التأمين", "الإعلان", "الضيافة",
                "الرسوم الحكومية", "مصاريف متفرقة"]

COMPANY = "شركة النور للتجارة والتوزيع"
LOCATION = "عمّان - المملكة الأردنية الهاشمية"
DOC_DATE = "21/12/2026"


def name():
    return f"{random.choice(FIRST)} {random.choice(LAST)}"


def n(x):
    return f"{x:,}"


def rdate():
    return f"{random.randint(1,28):02d}/{random.randint(1,12):02d}/2026"


# ---------------------------------------------------------------- page data
def build_pages():
    """Returns list of (title, columns[(header, weight)], rows, totals_row_or_None)."""
    pages = []

    # 1 payroll
    rows, tot = [], 0
    for i in range(1, 24):
        b = random.randrange(350, 1400, 10)
        a = random.randrange(0, 200, 10)
        dd = random.randrange(0, 80, 5)
        net = b + a - dd
        tot += net
        rows.append([i, name(), random.choice(DEPTS), b, a, dd, net])
    pages.append(("كشف الرواتب الشهري - كانون الأول 2026",
                  [("الرقم", .6), ("اسم الموظف", 2.2), ("القسم", 1.6), ("الراتب الأساسي", 1.3),
                   ("العلاوات", 1.1), ("الخصومات", 1.1), ("الصافي (دينار)", 1.4)],
                  rows, ["", "", "المجموع", "", "", "", n(tot)]))

    # 2 inventory
    rows = []
    for i in range(1, 24):
        q = random.randint(5, 900)
        p = round(random.uniform(0.4, 14), 2)
        rows.append([f"A-{1000+i}", random.choice(ITEMS), random.choice(["كيس", "علبة", "كرتون", "قطعة"]),
                     q, f"{p:.2f}", f"{q*p:,.2f}", random.choice(["المستودع 1", "المستودع 2", "المستودع 3"])])
    pages.append(("جرد المخزون السنوي",
                  [("رمز الصنف", 1.2), ("اسم الصنف", 2), ("الوحدة", 1), ("الكمية", 1),
                   ("السعر", 1), ("القيمة", 1.5), ("الموقع", 1.4)], rows, None))

    # 3 sales
    rows, ts = [], 0
    for i, m in enumerate(MONTHS):
        s = random.randint(18000, 52000)
        c = int(s * random.uniform(.55, .7))
        ts += s - c
        rows.append([i + 1, m, n(s), n(c), n(s - c), f"{(s-c)/s*100:.1f}%", random.randint(120, 480)])
    pages.append(("تقرير المبيعات الشهري - عام 2026",
                  [("م", .5), ("الشهر", 1.8), ("المبيعات", 1.4), ("التكلفة", 1.4), ("الربح", 1.4),
                   ("نسبة الربح", 1.2), ("عدد الفواتير", 1.3)],
                  rows, ["", "المجموع", "", "", n(ts), "", ""]))

    # 4 attendance
    rows = []
    for i in range(1, 24):
        st = random.choice(["حاضر", "حاضر", "حاضر", "متأخر", "إجازة", "غائب"])
        rows.append([i, name(), random.choice(DAYS),
                     "07:5%d" % random.randint(0, 9) if st != "غائب" else "-",
                     "16:0%d" % random.randint(0, 9) if st != "غائب" else "-", st, ""])
    pages.append(("سجل الحضور والانصراف الأسبوعي",
                  [("الرقم", .6), ("اسم الموظف", 2.2), ("اليوم", 1.3), ("الحضور", 1.1),
                   ("الانصراف", 1.1), ("الحالة", 1.1), ("ملاحظات", 1.6)], rows, None))

    # 5 invoices
    rows = []
    for i in range(1, 24):
        a = random.randint(80, 9000)
        rows.append([f"INV-{2600+i}", rdate(), name(), n(a), n(int(a * .16)), n(int(a * 1.16)),
                     random.choice(["مدفوعة", "مدفوعة", "معلقة", "متأخرة"])])
    pages.append(("قائمة الفواتير الصادرة",
                  [("رقم الفاتورة", 1.3), ("التاريخ", 1.3), ("العميل", 2.2), ("المبلغ", 1.2),
                   ("الضريبة 16%", 1.2), ("الإجمالي", 1.3), ("الحالة", 1.1)], rows, None))

    # 6 expenses
    rows = []
    for i, c in enumerate(EXPENSE_CATS):
        b = random.randrange(500, 9000, 50)
        a = int(b * random.uniform(.7, 1.2))
        rows.append([i + 1, c, n(b), n(a), n(b - a), f"{a/b*100:.0f}%",
                     random.choice(["ضمن الميزانية", "ضمن الميزانية", "تجاوز"])])
    pages.append(("ميزانية المصروفات التشغيلية",
                  [("م", .5), ("البند", 2.2), ("المخصص", 1.3), ("الفعلي", 1.3), ("الفرق", 1.2),
                   ("النسبة", 1), ("ملاحظات", 1.6)], rows, None))

    # 7 customer accounts
    rows = []
    for i in range(1, 24):
        db = random.randint(500, 15000)
        cr = random.randint(0, db)
        rows.append([1000 + i, name(), random.choice(CITIES), n(db), n(cr), n(db - cr), rdate()])
    pages.append(("كشف حسابات العملاء",
                  [("رقم الحساب", 1.1), ("اسم العميل", 2.2), ("المدينة", 1.2), ("مدين", 1.2),
                   ("دائن", 1.2), ("الرصيد", 1.2), ("آخر حركة", 1.3)], rows, None))

    # 8 grades
    rows = []
    for i in range(1, 24):
        g = [random.randint(55, 100) for _ in range(4)]
        t = sum(g)
        rows.append([i, name(), *g, t, "ناجح" if t / 4 >= 60 else "راسب"])
    pages.append(("كشف علامات الطلاب - الفصل الأول",
                  [("الرقم", .6), ("اسم الطالب", 2.2), ("الرياضيات", 1.1), ("العربية", 1.1),
                   ("العلوم", 1.1), ("الإنجليزية", 1.1), ("المجموع", 1), ("النتيجة", 1)], rows, None))

    # 9 purchase orders
    rows = []
    for i in range(1, 24):
        q = random.randint(10, 500)
        p = round(random.uniform(1, 40), 2)
        rows.append([f"PO-{500+i}", rdate(), random.choice(SUPPLIERS), random.choice(ITEMS),
                     q, f"{p:.2f}", f"{q*p:,.2f}"])
    pages.append(("سجل أوامر الشراء",
                  [("رقم الأمر", 1.1), ("التاريخ", 1.2), ("المورد", 1.7), ("الصنف", 1.8),
                   ("الكمية", .9), ("السعر", .9), ("الإجمالي", 1.3)], rows, None))

    # 10 quarterly summary
    rows = []
    for r in ["الإيرادات", "تكلفة المبيعات", "إجمالي الربح", "المصاريف الإدارية",
              "المصاريف التسويقية", "الاستهلاك", "صافي الربح قبل الضريبة", "الضريبة", "صافي الربح"]:
        v = [random.randint(20000, 90000) for _ in range(4)]
        rows.append([r, *[n(x) for x in v], n(sum(v))])
    pages.append(("الملخص المالي السنوي حسب الأرباع",
                  [("البند", 2.6), ("الربع الأول", 1.4), ("الربع الثاني", 1.4),
                   ("الربع الثالث", 1.4), ("الربع الرابع", 1.4), ("الإجمالي", 1.5)], rows, None))
    return pages


# ---------------------------------------------------------------- rendering
def draw_cell(dr, x0, x1, y0, y1, text, font):
    t = ar(text)
    tw = dr.textlength(t, font=font)
    dr.text(((x0 + x1) / 2 - tw / 2, (y0 + y1) / 2 - font.size * 0.62), t, font=font, fill=(20, 20, 25))


def render(idx, total_pages, title, cols, rows, totals):
    img = Image.new("RGB", (W, H), (255, 255, 255))
    dr = ImageDraw.Draw(img)
    m = 70

    f30b, f22 = F(30, True), F(22)
    dr.text((W - m - dr.textlength(ar(COMPANY), font=f30b), m), ar(COMPANY), font=f30b, fill=(15, 15, 20))
    dr.text((m, m + 4), ar(f"صفحة {idx} من {total_pages}"), font=f22, fill=(40, 40, 45))
    dr.text((m, m + 34), ar(f"التاريخ: {DOC_DATE}"), font=f22, fill=(40, 40, 45))
    dr.text((W - m - dr.textlength(ar(LOCATION), font=f22), m + 44), ar(LOCATION), font=f22, fill=(40, 40, 45))
    dr.line([(m, m + 100), (W - m, m + 100)], fill=(30, 30, 30), width=3)

    tf = F(38, True)
    tt = ar(title)
    dr.text(((W - dr.textlength(tt, font=tf)) / 2, m + 125), tt, font=tf, fill=(10, 10, 15))

    tw = sum(w for _, w in cols)
    full = W - 2 * m
    xs, x = [], W - m  # columns laid out right-to-left
    for _, w in cols:
        cw = full * w / tw
        xs.append((x - cw, x))
        x -= cw

    top, hh = m + 210, 70
    rh = (H - top - m - 150 - hh) // (len(rows) + (1 if totals else 0))
    rh = min(rh, 62)

    dr.rectangle([m, top, W - m, top + hh], fill=(215, 215, 215))
    for (x0, x1), (h, _) in zip(xs, cols):
        draw_cell(dr, x0, x1, top, top + hh, h, F(19, True))

    y = top + hh
    allrows = rows + ([totals] if totals else [])
    for ri, r in enumerate(allrows):
        last = bool(totals) and ri == len(allrows) - 1
        if last:
            dr.rectangle([m, y, W - m, y + rh], fill=(225, 225, 225))
        elif ri % 2 == 1:
            dr.rectangle([m, y, W - m, y + rh], fill=(244, 244, 244))
        for (x0, x1), v in zip(xs, r):
            draw_cell(dr, x0, x1, y, y + rh, v, F(22, last))
        y += rh

    bottom = y
    for yy in [top] + [top + hh + rh * i for i in range(len(allrows) + 1)]:
        dr.line([(m, yy), (W - m, yy)], fill=(60, 60, 60), width=2)
    for x0, x1 in xs:
        dr.line([(x0, top), (x0, bottom)], fill=(60, 60, 60), width=2)
    dr.line([(W - m, top), (W - m, bottom)], fill=(60, 60, 60), width=2)

    sy = bottom + 60
    for lab, xc in [("المدير المالي", W - m - 170), ("المحاسب", W / 2), ("المدير العام", m + 170)]:
        t = ar(lab)
        dr.text((xc - dr.textlength(t, font=f22) / 2, sy), t, font=f22, fill=(30, 30, 35))
        dr.line([(xc - 130, sy + 70), (xc + 130, sy + 70)], fill=(60, 60, 60), width=2)
    return img


def scan_effect(img):
    """Grey paper, uneven light, noise, specks, slight tilt, dark scanner bed."""
    a = np.array(img.convert("L")).astype(np.float32)
    a = cv2.GaussianBlur(a, (0, 0), 0.9)
    a = a * 0.88 + 10
    yy, xx = np.mgrid[0:H, 0:W]
    g = (1 - 0.10 * ((xx / W - 0.5 + random.uniform(-.2, .2)) ** 2 + (yy / H - 0.5) ** 2) * 3
         - 0.05 * (xx / W) * random.choice([-1, 1]))
    a *= g
    a += np.random.normal(0, 5, a.shape)
    for _ in range(random.randint(25, 60)):
        cv2.circle(a, (random.randrange(W), random.randrange(H)), random.randint(1, 2),
                   random.randint(80, 150), -1)
    a = np.clip(a, 0, 255).astype(np.uint8)

    ang = random.uniform(-1.1, 1.1)
    pad = 40
    bed = np.full((H + 2 * pad, W + 2 * pad), 35, np.uint8)
    bed[pad:pad + H, pad:pad + W] = a
    M = cv2.getRotationMatrix2D(((W + 2 * pad) / 2, (H + 2 * pad) / 2), ang, 1.0)
    rot = cv2.warpAffine(bed, M, (W + 2 * pad, H + 2 * pad), borderValue=35, flags=cv2.INTER_CUBIC)
    out = rot[pad - 14:pad + H + 14, pad - 14:pad + W + 14]
    return cv2.GaussianBlur(out, (0, 0), 0.5)


def to_jpeg(arr_or_img, quality=72):
    if isinstance(arr_or_img, Image.Image):
        arr_or_img = np.array(arr_or_img.convert("RGB"))[:, :, ::-1]
    ok, buf = cv2.imencode(".jpg", arr_or_img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return buf.tobytes()


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Generate a fake scanned Arabic documents PDF.")
    ap.add_argument("-o", "--output", default="arabic_scanned_documents.pdf")
    ap.add_argument("--seed", type=int, default=7, help="seed for reproducible output (default 7)")
    ap.add_argument("--random", action="store_true", help="use a fresh random seed every run")
    ap.add_argument("--clean", action="store_true", help="skip the scan effect")
    ap.add_argument("--font", help="path to an Arabic-capable .ttf font")
    args = ap.parse_args()

    if not features.check("raqm"):
        sys.exit("Your Pillow build lacks Raqm support, which Arabic needs. "
                 "Try: pip install --upgrade pillow (or install libraqm).")
    pick_fonts(args.font)

    seed = random.SystemRandom().randrange(1, 10**9) if args.random else args.seed
    random.seed(seed)
    np.random.seed(seed)
    print(f"Seed: {seed}")

    pages = build_pages()
    jpgs = []
    for i, (title, cols, rows, totals) in enumerate(pages, 1):
        img = render(i, len(pages), title, cols, rows, totals)
        jpgs.append(to_jpeg(img if args.clean else scan_effect(img)))
        print(f"Rendered page {i}/{len(pages)}")

    with open(args.output, "wb") as f:
        f.write(img2pdf.convert(jpgs))
    print(f"Saved {args.output}")


if __name__ == "__main__":
    main()
