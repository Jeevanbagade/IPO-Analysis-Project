from __future__ import annotations

import csv
import math
import os
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Iterable, Sequence

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter

from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate, Flowable, Frame, Image, KeepTogether, NextPageTemplate,
    PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
DATA = ROOT / "data"
FIG = ROOT / "figures"
for folder in (OUT, DATA, FIG):
    folder.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Fonts and palette
# ---------------------------------------------------------------------------
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
pdfmetrics.registerFont(TTFont("DV", str(FONT_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DV-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))
# The sandbox font package does not include an oblique face; use the regular face for italics.
pdfmetrics.registerFont(TTFont("DV-Oblique", str(FONT_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-Bold", italic="DV-Oblique", boldItalic="DV-Bold")

NAVY = HexColor("#0B1F3A")
NAVY_2 = HexColor("#163A5F")
TEAL = HexColor("#00A6A6")
TEAL_DARK = HexColor("#007C83")
GOLD = HexColor("#F2B134")
INK = HexColor("#1D2733")
GREY = HexColor("#5C6B7A")
LIGHT = HexColor("#F2F6FA")
LIGHT_TEAL = HexColor("#E8F7F6")
LIGHT_GOLD = HexColor("#FFF6DF")
LINE = HexColor("#D8E1EA")
WHITE = colors.white
RED = HexColor("#B54747")

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.titlesize": 11,
    "axes.labelsize": 9,
    "axes.edgecolor": "#B8C4D1",
    "axes.linewidth": 0.8,
    "xtick.color": "#465565",
    "ytick.color": "#465565",
    "text.color": "#1D2733",
    "axes.labelcolor": "#465565",
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})

# ---------------------------------------------------------------------------
# Audited data and calculations
# ---------------------------------------------------------------------------
YEARS = ["FY2024", "FY2025", "FY2026"]
FIN = {
    "Revenue from operations": [69829.057, 69192.888, 70763.334],
    "Other income": [1473.268, 870.049, 949.035],
    "Total income": [71302.325, 70062.937, 71712.369],
    "Profit before tax": [8239.870, 7591.349, 7243.057],
    "Profit for the year / PAT": [6060.044, 5640.214, 5431.520],
    "Total assets": [26349.245, 30097.359, 34404.258],
    "Total equity": [10665.657, 16296.465, 20015.018],
    "Total liabilities": [15683.588, 13800.894, 14389.240],
    "Borrowings": [767.915, 791.825, 996.504],
    "EPS (₹)": [74.58, 69.41, 66.85],
    "Current assets": [16124.043, 16032.341, 18476.708],
    "Current liabilities": [12997.187, 11266.323, 11875.684],
    "Cash and bank balances": [9017.345, 8579.170, 10551.978],
}
SHARES_MN = 812.5411  # million shares
ISSUE_PRICE = 1960.0
LIST_NSE = 1819.60
LIST_BSE = 1820.40
CLOSE_30D = 1829.80
CLOSE_90D = 1789.10
CLOSE_FY25 = 1707.65
CLOSE_FY26 = 1778.00

rev = FIN["Revenue from operations"]
pat = FIN["Profit for the year / PAT"]
assets = FIN["Total assets"]
equity = FIN["Total equity"]
liabilities = FIN["Total liabilities"]
borrowings = FIN["Borrowings"]
eps = FIN["EPS (₹)"]

rev_growth = [None] + [(rev[i] / rev[i-1] - 1) * 100 for i in range(1, 3)]
pat_growth = [None] + [(pat[i] / pat[i-1] - 1) * 100 for i in range(1, 3)]
net_margin = [pat[i] / rev[i] * 100 for i in range(3)]
current_ratio = [FIN["Current assets"][i] / FIN["Current liabilities"][i] for i in range(3)]
debt_equity = [borrowings[i] / equity[i] * 100 for i in range(3)]
bvps = [equity[i] * 10 / SHARES_MN for i in range(3)]  # ₹ crore to ₹ million, then ÷ million shares
roe = [pat[i] / ((equity[i] + (equity[i-1] if i else equity[i])) / 2) * 100 for i in range(3)]
ebitda = [9132.616, 8953.8, 8598.5]  # company-defined, excluding other income
ebitda_margin = [ebitda[i] / rev[i] * 100 for i in range(3)]

ISSUE_MCAP = ISSUE_PRICE * SHARES_MN / 10  # ₹ million ÷ 10 = ₹ crore
ISSUE_PE = ISSUE_PRICE / eps[0]
ISSUE_PB = ISSUE_PRICE / bvps[0]
LIST_PE = LIST_NSE / eps[0]
LIST_PB = LIST_NSE / bvps[0]
FY25_PE = CLOSE_FY25 / eps[1]
FY25_PB = CLOSE_FY25 / bvps[1]
FY26_PE = CLOSE_FY26 / eps[2]
FY26_PB = CLOSE_FY26 / bvps[2]

PEERS = [
    ("Maruti Suzuki India", 12602.90, 429.01, 2723.77, 29.38),
    ("Tata Motors", 930.70, 81.89, 221.67, 11.36),
    ("Mahindra & Mahindra", 3017.05, 100.70, 594.08, 29.96),
    ("Hyundai Motor India (issue)", 1960.00, 74.58, 131.26, 26.28),
]

# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------
def indian(value: float | int | None, decimals: int = 2) -> str:
    if value is None:
        return "—"
    sign = "−" if value < 0 else ""
    value = abs(value)
    quantum = Decimal("1").scaleb(-decimals)
    rounded = Decimal(str(value)).quantize(quantum, rounding=ROUND_HALF_UP)
    fixed = f"{rounded:.{decimals}f}"
    whole, _, frac = fixed.partition(".")
    if len(whole) > 3:
        last = whole[-3:]
        rest = whole[:-3]
        groups = []
        while rest:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        whole = ",".join(groups + [last])
    return sign + whole + (("." + frac) if decimals else "")


def pct(value: float | None, decimals: int = 2, sign: bool = False) -> str:
    if value is None:
        return "—"
    prefix = "+" if sign and value > 0 else ""
    return f"{prefix}{value:.{decimals}f}%"


def multiple(value: float, decimals: int = 2) -> str:
    return f"{value:.{decimals}f}x"


def write_csv_data() -> None:
    with (DATA / "financial_data.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["Metric", *YEARS, "Unit / definition"])
        for key, vals in FIN.items():
            unit = "₹ crore"
            if key == "EPS (₹)":
                unit = "₹ per share"
            writer.writerow([key, *[f"{v:.6f}" for v in vals], unit])
        for key, vals in {
            "Revenue growth": rev_growth,
            "PAT growth": pat_growth,
            "Net margin": net_margin,
            "Current ratio": current_ratio,
            "Debt/equity": debt_equity,
            "BVPS": bvps,
            "Average-equity ROE": roe,
            "EBITDA margin (company-defined)": ebitda_margin,
        }.items():
            unit = "%" if key not in {"Current ratio", "BVPS"} else ("x" if key == "Current ratio" else "₹ per share")
            writer.writerow([key, *["" if v is None else f"{v:.6f}" for v in vals], unit])
    with (DATA / "valuation_data.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["Reference", "Date", "Price ₹", "EPS basis", "EPS ₹", "P/E x", "BVPS ₹", "P/B x", "Return vs issue %"])
        rows = [
            ("Issue", "17-Oct-2024", ISSUE_PRICE, "FY2024", eps[0], ISSUE_PE, bvps[0], ISSUE_PB, 0.0),
            ("NSE listing close", "22-Oct-2024", LIST_NSE, "FY2024", eps[0], LIST_PE, bvps[0], LIST_PB, (LIST_NSE/ISSUE_PRICE-1)*100),
            ("30-day close", "30th calendar day", CLOSE_30D, "FY2024", eps[0], CLOSE_30D/eps[0], bvps[0], CLOSE_30D/bvps[0], (CLOSE_30D/ISSUE_PRICE-1)*100),
            ("90-day close", "90th calendar day", CLOSE_90D, "FY2024", eps[0], CLOSE_90D/eps[0], bvps[0], CLOSE_90D/bvps[0], (CLOSE_90D/ISSUE_PRICE-1)*100),
            ("FY2025 close", "31-Mar-2025", CLOSE_FY25, "FY2025", eps[1], FY25_PE, bvps[1], FY25_PB, (CLOSE_FY25/ISSUE_PRICE-1)*100),
            ("FY2026 close", "30-Mar-2026", CLOSE_FY26, "FY2026", eps[2], FY26_PE, bvps[2], FY26_PB, (CLOSE_FY26/ISSUE_PRICE-1)*100),
        ]
        writer.writerows(rows)

# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------
def savefig(fig, name: str) -> None:
    path = FIG / name
    fig.savefig(path, dpi=240, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return str(path)


def make_charts() -> dict[str, str]:
    charts = {}
    # Revenue and PAT
    fig, ax = plt.subplots(figsize=(7.2, 2.85))
    x = np.arange(3)
    bars = ax.bar(x, rev, width=0.52, color="#0B1F3A", label="Revenue from operations")
    ax.set_ylabel("Revenue (₹ crore)")
    ax.set_xticks(x, YEARS)
    ax.set_ylim(0, max(rev) * 1.22)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v:,.0f}"))
    ax.grid(axis="y", color="#E4EAF0", linewidth=0.7)
    ax.set_axisbelow(True)
    for b, v in zip(bars, rev):
        ax.text(b.get_x()+b.get_width()/2, v+900, f"₹{v:,.0f}", ha="center", va="bottom", fontsize=8, color="#0B1F3A")
    ax2 = ax.twinx()
    ax2.plot(x, pat, color="#00A6A6", marker="o", linewidth=2.2, markersize=5, label="PAT")
    ax2.set_ylabel("PAT (₹ crore)", color="#007C83")
    ax2.set_ylim(0, max(pat) * 1.35)
    ax2.tick_params(axis="y", colors="#007C83")
    for xi, v in zip(x, pat):
        ax2.text(xi, v+170, f"₹{v:,.0f}", ha="center", va="bottom", fontsize=8, color="#007C83")
    for spine in ["top"]:
        ax.spines[spine].set_visible(False)
        ax2.spines[spine].set_visible(False)
    fig.tight_layout()
    charts["revenue_pat"] = savefig(fig, "01_revenue_pat.png")

    # Balance sheet stack
    fig, ax = plt.subplots(figsize=(7.2, 2.75))
    ax.bar(x, equity, width=0.5, color="#00A6A6", label="Total equity")
    ax.bar(x, liabilities, bottom=equity, width=0.5, color="#B9CBE0", label="Total liabilities")
    ax.set_xticks(x, YEARS)
    ax.set_ylabel("₹ crore")
    ax.set_ylim(0, max(assets) * 1.18)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v:,.0f}"))
    ax.grid(axis="y", color="#E4EAF0", linewidth=0.7)
    ax.set_axisbelow(True)
    for xi, e, l, a in zip(x, equity, liabilities, assets):
        ax.text(xi, a+550, f"Assets ₹{a:,.0f}", ha="center", va="bottom", fontsize=8, color="#0B1F3A")
        ax.text(xi, e/2, f"{e:,.0f}", ha="center", va="center", fontsize=8, color="white", fontweight="bold")
        ax.text(xi, e+l/2, f"{l:,.0f}", ha="center", va="center", fontsize=8, color="#0B1F3A")
    ax.legend(loc="upper left", frameon=False, ncol=2, fontsize=8)
    for spine in ["top", "right"]:
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    charts["balance_sheet"] = savefig(fig, "02_balance_sheet.png")

    # Margins and ROE
    fig, ax = plt.subplots(figsize=(7.2, 2.65))
    ax.plot(x, net_margin, marker="o", linewidth=2, color="#0B1F3A", label="PAT / revenue")
    ax.plot(x, ebitda_margin, marker="s", linewidth=2, color="#00A6A6", label="EBITDA margin (company-defined)")
    ax.plot(x, roe, marker="^", linewidth=2, color="#F2B134", label="Average-equity ROE")
    ax.set_xticks(x, YEARS)
    ax.set_ylabel("%")
    ax.set_ylim(0, max(roe) * 1.18)
    ax.grid(axis="y", color="#E4EAF0", linewidth=0.7)
    ax.set_axisbelow(True)
    for vals, color in [(net_margin, "#0B1F3A"), (ebitda_margin, "#007C83"), (roe, "#B77A00")]:
        for xi, v in zip(x, vals):
            ax.text(xi, v+1.3, f"{v:.1f}%", ha="center", va="bottom", fontsize=7.5, color=color)
    ax.legend(loc="lower left", frameon=False, ncol=3, fontsize=7.2)
    for spine in ["top", "right"]:
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    charts["margins_roe"] = savefig(fig, "03_margins_roe.png")

    # Operating mix, FY26
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.35), gridspec_kw={"width_ratios": [1.15, 1]})
    body_labels = ["SUV", "Hatchback", "Sedan"]
    body_vals = [68.3, 18.4, 13.3]
    fuel_labels = ["Petrol", "Diesel", "CNG", "EV"]
    fuel_vals = [62.0, 20.8, 16.2, 1.0]
    axes[0].barh(body_labels[::-1], body_vals[::-1], color=["#B9CBE0", "#00A6A6", "#0B1F3A"])
    axes[0].set_xlim(0, 80)
    axes[0].set_title("Domestic body-type mix", loc="left", fontsize=9.5, fontweight="bold")
    axes[0].set_xlabel("% of domestic units")
    for i, v in enumerate(body_vals[::-1]):
        axes[0].text(v+1, i, f"{v:.1f}%", va="center", fontsize=8)
    axes[1].barh(fuel_labels[::-1], fuel_vals[::-1], color=["#F2B134", "#00A6A6", "#163A5F", "#B9CBE0"])
    axes[1].set_xlim(0, 75)
    axes[1].set_title("Domestic fuel mix", loc="left", fontsize=9.5, fontweight="bold")
    axes[1].set_xlabel("% of domestic units")
    for i, v in enumerate(fuel_vals[::-1]):
        axes[1].text(v+1, i, f"{v:.1f}%", va="center", fontsize=8)
    for ax in axes:
        ax.grid(axis="x", color="#E4EAF0", linewidth=0.7)
        ax.set_axisbelow(True)
        for spine in ["top", "right"]:
            ax.spines[spine].set_visible(False)
    fig.tight_layout()
    charts["operating_mix"] = savefig(fig, "04_operating_mix.png")

    # Price journey
    fig, ax = plt.subplots(figsize=(7.2, 2.85))
    labels = ["Issue", "NSE listing", "30-day close", "90-day close", "FY25 close", "FY26 close"]
    prices = [ISSUE_PRICE, LIST_NSE, CLOSE_30D, CLOSE_90D, CLOSE_FY25, CLOSE_FY26]
    xx = np.arange(len(labels))
    ax.plot(xx, prices, color="#0B1F3A", marker="o", linewidth=2.2, markersize=5)
    ax.axhline(ISSUE_PRICE, color="#F2B134", linestyle="--", linewidth=1.4, label="Issue price ₹1,960")
    ax.set_xticks(xx, labels, rotation=0)
    ax.set_ylabel("Share price (₹)")
    ax.set_ylim(min(prices)*0.94, max(prices)*1.04)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v:,.0f}"))
    ax.grid(axis="y", color="#E4EAF0", linewidth=0.7)
    ax.set_axisbelow(True)
    for xi, v in zip(xx, prices):
        ax.text(xi, v+18, f"₹{v:,.2f}", ha="center", va="bottom", fontsize=7.6, color="#0B1F3A")
    ax.legend(loc="upper right", frameon=False, fontsize=8)
    for spine in ["top", "right"]:
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    charts["price_journey"] = savefig(fig, "05_price_journey.png")
    return charts

# ---------------------------------------------------------------------------
# ReportLab styles and helpers
# ---------------------------------------------------------------------------
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="H1X", fontName="DV-Bold", fontSize=18, leading=22, textColor=NAVY, spaceAfter=10))
styles.add(ParagraphStyle(name="H2X", fontName="DV-Bold", fontSize=11.7, leading=15, textColor=TEAL_DARK, spaceBefore=8, spaceAfter=5))
styles.add(ParagraphStyle(name="BodyX", fontName="DV", fontSize=9.55, leading=13.7, textColor=INK, spaceAfter=6, alignment=TA_LEFT))
styles.add(ParagraphStyle(name="BodyTight", fontName="DV", fontSize=9.1, leading=12.5, textColor=INK, spaceAfter=4))
styles.add(ParagraphStyle(name="SmallX", fontName="DV", fontSize=8.1, leading=10.8, textColor=GREY, spaceAfter=4))
styles.add(ParagraphStyle(name="CaptionX", fontName="DV-Oblique", fontSize=7.9, leading=10.2, textColor=GREY, spaceBefore=3, spaceAfter=7))
styles.add(ParagraphStyle(name="TableBodyX", fontName="DV", fontSize=7.9, leading=10.3, textColor=INK))
styles.add(ParagraphStyle(name="TableBodySmall", fontName="DV", fontSize=7.2, leading=9.3, textColor=INK))
styles.add(ParagraphStyle(name="TableHeadX", fontName="DV-Bold", fontSize=7.8, leading=10.1, textColor=WHITE))
styles.add(ParagraphStyle(name="CalloutLabel", fontName="DV-Bold", fontSize=8.4, leading=11, textColor=TEAL_DARK, spaceAfter=2))
styles.add(ParagraphStyle(name="CalloutBody", fontName="DV", fontSize=8.7, leading=12.1, textColor=INK))
styles.add(ParagraphStyle(name="BulletX", fontName="DV", fontSize=9.25, leading=13.1, textColor=INK, leftIndent=12, bulletIndent=1, spaceAfter=4))
styles.add(ParagraphStyle(name="RefX", fontName="DV", fontSize=7.75, leading=10.25, textColor=INK, spaceAfter=6, splitLongWords=1))
styles.add(ParagraphStyle(name="TOCX", fontName="DV", fontSize=9.2, leading=13, textColor=INK))
styles.add(ParagraphStyle(name="MetricValue", fontName="DV-Bold", fontSize=16, leading=19, textColor=NAVY, alignment=TA_CENTER))
styles.add(ParagraphStyle(name="MetricLabel", fontName="DV", fontSize=7.8, leading=10, textColor=GREY, alignment=TA_CENTER))

PAGE_W, PAGE_H = A4
LEFT = 18 * mm
RIGHT = 18 * mm
TOP = 20 * mm
BOTTOM = 17 * mm
CONTENT_W = PAGE_W - LEFT - RIGHT
CONTENT_H = PAGE_H - TOP - BOTTOM


def P(text: str, style: str = "BodyX") -> Paragraph:
    return Paragraph(text, styles[style])


def bullet(text: str, style: str = "BulletX") -> Paragraph:
    return Paragraph(text, styles[style], bulletText="•")


def heading(num: str, title: str, subtitle: str | None = None) -> list[Flowable]:
    items: list[Flowable] = [P(f"{num}. {title}", "H1X")]
    if subtitle:
        items.append(P(subtitle, "SmallX"))
    return items


def subhead(text: str) -> Paragraph:
    return P(text, "H2X")


def caption(text: str) -> Paragraph:
    return P(text, "CaptionX")


def make_table(
    rows: Sequence[Sequence[str]],
    widths: Sequence[float],
    *,
    header: bool = True,
    font: str = "TableBodyX",
    numeric_cols: Iterable[int] = (),
    header_bg: colors.Color = NAVY,
    paddings: tuple[float, float, float, float] = (5, 5, 4, 4),
) -> Table:
    numeric_cols = set(numeric_cols)
    converted = []
    for r_idx, row in enumerate(rows):
        out = []
        for c_idx, cell in enumerate(row):
            if isinstance(cell, Flowable):
                out.append(cell)
                continue
            st = styles["TableHeadX"] if header and r_idx == 0 else styles[font]
            if not (header and r_idx == 0) and c_idx in numeric_cols:
                st = ParagraphStyle(name=f"num-{r_idx}-{c_idx}", parent=st, alignment=TA_RIGHT)
            out.append(Paragraph(str(cell), st))
        converted.append(out)
    tbl = Table(converted, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
    cmds = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), paddings[0]),
        ("RIGHTPADDING", (0, 0), (-1, -1), paddings[1]),
        ("TOPPADDING", (0, 0), (-1, -1), paddings[2]),
        ("BOTTOMPADDING", (0, 0), (-1, -1), paddings[3]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.35, LINE),
    ]
    if header:
        cmds += [("BACKGROUND", (0, 0), (-1, 0), header_bg), ("LINEBELOW", (0, 0), (-1, 0), 0.8, header_bg)]
        start = 1
    else:
        start = 0
    for r in range(start, len(rows)):
        if (r - start) % 2 == 1:
            cmds.append(("BACKGROUND", (0, r), (-1, r), LIGHT))
    tbl.setStyle(TableStyle(cmds))
    return tbl


def callout(label: str, text: str, *, kind: str = "fact") -> Table:
    bg = LIGHT_TEAL if kind == "fact" else (LIGHT_GOLD if kind == "analysis" else LIGHT)
    bar = TEAL if kind == "fact" else (GOLD if kind == "analysis" else NAVY_2)
    label_color = TEAL_DARK if kind == "fact" else (HexColor("#9A6800") if kind == "analysis" else NAVY)
    lab_style = ParagraphStyle(name="co-label", parent=styles["CalloutLabel"], textColor=label_color)
    tbl = Table([[Paragraph(label, lab_style)], [P(text, "CalloutBody")]], colWidths=[CONTENT_W])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("BOX", (0, 0), (-1, -1), 0.45, LINE),
        ("LINEBEFORE", (0, 0), (0, -1), 3, bar),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, 0), 6),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 1),
        ("TOPPADDING", (0, 1), (-1, 1), 1),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 7),
    ]))
    return tbl


def metric_cards(cards: Sequence[tuple[str, str]]) -> Table:
    cells = []
    for value, label in cards:
        cells.append([P(value, "MetricValue"), P(label, "MetricLabel")])
    # Arrange as one row of nested tables
    nested = []
    for value, label in cards:
        t = Table([[P(value, "MetricValue")], [P(label, "MetricLabel")]], colWidths=[CONTENT_W/len(cards)-6])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
            ("BOX", (0, 0), (-1, -1), 0.5, LINE),
            ("TOPPADDING", (0, 0), (-1, 0), 8),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 1),
            ("TOPPADDING", (0, 1), (-1, 1), 1),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 7),
        ]))
        nested.append(t)
    row = Table([nested], colWidths=[CONTENT_W/len(cards)]*len(cards))
    row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]))
    return row


def add_image(story: list[Flowable], path: str, width: float = CONTENT_W, height: float | None = None) -> None:
    img = Image(path)
    if height is None:
        ratio = img.imageHeight / img.imageWidth
        height = width * ratio
    img.drawWidth = width
    img.drawHeight = height
    story.append(img)


class CoverPage(Flowable):
    def __init__(self) -> None:
        super().__init__()
        self.width = PAGE_W
        self.height = PAGE_H

    def draw(self) -> None:
        c = self.canv
        c.saveState()
        c.setFillColor(NAVY)
        c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)
        # Geometric accent
        c.setFillColor(NAVY_2)
        c.rect(PAGE_W*0.72, 0, PAGE_W*0.28, PAGE_H, fill=1, stroke=0)
        c.setFillColor(TEAL)
        c.rect(PAGE_W*0.72, PAGE_H*0.58, PAGE_W*0.28, PAGE_H*0.07, fill=1, stroke=0)
        c.setFillColor(GOLD)
        c.rect(24*mm, PAGE_H*0.37, 34*mm, 2.2*mm, fill=1, stroke=0)
        # Small kicker
        c.setFillColor(HexColor("#A9D8DD"))
        c.setFont("DV-Bold", 10)
        c.drawString(24*mm, PAGE_H-34*mm, "INDIAN EQUITY MARKET STUDY")
        # Main title
        c.setFillColor(WHITE)
        c.setFont("DV-Bold", 29)
        c.drawString(24*mm, PAGE_H-62*mm, "IPO Analysis and")
        c.drawString(24*mm, PAGE_H-75*mm, "Company Evaluation")
        c.setFont("DV-Bold", 19)
        c.setFillColor(HexColor("#BFE9E7"))
        c.drawString(24*mm, PAGE_H-94*mm, "Hyundai Motor India Limited")
        c.setFont("DV", 11)
        c.setFillColor(WHITE)
        c.drawString(24*mm, PAGE_H-106*mm, "Offer for Sale • October 2024 • NSE: HYUNDAI | BSE: 544274")
        # Submission block.
        y = PAGE_H*0.22
        c.setFillColor(HexColor("#BFD0E2"))
        c.setFont("DV-Bold", 8.6)
        c.drawString(24*mm, y+18*mm, "SUBMITTED BY")
        c.setFillColor(WHITE)
        c.setFont("DV-Bold", 16)
        c.drawString(24*mm, y+7*mm, "JEEVAN BAGADE")
        c.setStrokeColor(HexColor("#47617F"))
        c.line(24*mm, 31*mm, PAGE_W-24*mm, 31*mm)
        c.setFillColor(HexColor("#A9B9CC"))
        c.setFont("DV", 8)
        c.drawString(24*mm, 23*mm, "For academic study only • Not investment advice or a recommendation")
        c.restoreState()


class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs) -> None:
        canvas.Canvas.__init__(self, *args, **kwargs)
        self._saved_page_states = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        page_count = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(page_count)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_page_number(self, page_count: int) -> None:
        self.saveState()
        self.setFont("DV", 7.6)
        self.setFillColor(GREY)
        self.drawRightString(PAGE_W-18*mm, 9.2*mm, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()


def content_page(c: canvas.Canvas, doc) -> None:
    c.saveState()
    c.setStrokeColor(LINE)
    c.setLineWidth(0.5)
    c.line(LEFT, PAGE_H-13.5*mm, PAGE_W-RIGHT, PAGE_H-13.5*mm)
    c.setFont("DV-Bold", 7.5)
    c.setFillColor(NAVY)
    c.drawString(LEFT, PAGE_H-10.3*mm, "HYUNDAI MOTOR INDIA LIMITED  |  IPO ANALYSIS")
    c.setFont("DV", 7.3)
    c.setFillColor(GREY)
    c.drawRightString(PAGE_W-RIGHT, PAGE_H-10.3*mm, "Academic Report")
    c.line(LEFT, 13.5*mm, PAGE_W-RIGHT, 13.5*mm)
    c.setFont("DV", 7.3)
    c.setFillColor(GREY)
    c.drawString(LEFT, 9.2*mm, "Academic study • Not investment advice")
    c.restoreState()

# ---------------------------------------------------------------------------
# Page content
# ---------------------------------------------------------------------------
def page_cover(story: list[Flowable]) -> None:
    story.append(CoverPage())
    story.append(NextPageTemplate("content"))
    story.append(PageBreak())


def page_executive_summary(story: list[Flowable]) -> None:
    story += [P("Executive Summary", "H1X"), P("Hyundai Motor India Limited (HMIL) | IPO of 142,194,700 equity shares | October 2024", "SmallX"), Spacer(1, 5)]
    story.append(metric_cards([
        ("₹27,858.75", "Final offer size (₹ crore)"),
        ("₹1,960", "Issue price"),
        ("−7.16%", "NSE listing-day return"),
        ("₹5,431.52", "FY2026 PAT (₹ crore)"),
    ]))
    story.append(Spacer(1, 9))
    story.append(P(
        "Hyundai Motor India Limited, India’s second-largest passenger-vehicle manufacturer at the time of its offer, "
        "listed on NSE and BSE on 22 October 2024 after a three-day bidding window. The offer was entirely an "
        "<b>Offer for Sale (OFS)</b> by promoter Hyundai Motor Company (HMC): no new shares were issued and HMIL "
        "received no proceeds. The final allotment size was ₹27,858.747 crore at ₹1,960 per share, within a "
        "₹1,865–₹1,960 price band. The issue represented 17.50% of post-offer equity and left HMC with 82.50%. [1][5]"
    ))
    story.append(P(
        "The investment case at the IPO combined a scaled domestic franchise, an export platform and a product mix "
        "increasingly tilted toward SUVs. Against those strengths, the offer carried a full valuation: 26.28x FY2024 "
        "EPS and 14.93x FY2024 book value per share. The RHP peer group’s FY2024 P/E average was 23.57x, implying an "
        "approximately 11.5% premium on that measure. The premium required confidence in sustained margins, product "
        "renewal and capacity expansion rather than reliance on listing gains. [4]"
    ))
    story.append(P(
        "Audited consolidated results show that this confidence was tested. Revenue was broadly flat over FY2024–FY2026 "
        "(₹69,829.06 crore to ₹70,763.33 crore), while PAT declined from ₹6,060.04 crore to ₹5,431.52 crore. Net margin "
        "fell from 8.68% to 7.68%, and average-equity ROE fell from 39.45% in FY2025 to 29.92% in FY2026. Balance-sheet "
        "strength improved: equity rose to ₹20,015.02 crore, borrowings were ₹996.50 crore and cash plus bank balances "
        "were ₹10,551.98 crore at 31 March 2026. [10][13][14]"
    ))
    story.append(P(
        "The shares closed their first session at ₹1,819.60 on NSE, 7.16% below issue. At the FY2025 year-end close of "
        "₹1,707.65 the price return was −12.87%; at the last trading day before 31 March 2026, ₹1,778.00, it was −9.29%. "
        "These are price-only returns, exclude dividends and are not live quotations. [6][8]"
    ))
    story.append(subhead("Key conclusions"))
    story += [
        bullet("<b>Structure matters:</b> the IPO created public ownership and liquidity but did not inject fresh capital into HMIL."),
        bullet("<b>Valuation mattered:</b> the offer priced in quality; subsequent earnings pressure made the multiple harder to sustain."),
        bullet("<b>Operations diverged:</b> FY2026 exports grew 16.4% while domestic volumes fell 2.3%, leaving total growth at only 1.7%. [15]"),
        bullet("<b>Financial resilience remained:</b> low borrowings and a large cash buffer supported investment, including the Pune plant."),
        bullet("<b>IPO success is multidimensional:</b> a negative listing return does not by itself invalidate the business, but it does require explanation against the original price and expectations."),
    ]
    story.append(Spacer(1, 4))
    story.append(callout(
        "Scope and disclaimer",
        "This report separates reported facts from analyst interpretation, uses audited consolidated Ind AS data, and does not "
        "make a buy/sell recommendation. Market observations end on 30 March 2026; no verified official closing price after that date is used.",
        kind="note",
    ))
    story.append(PageBreak())


def page_contents(story: list[Flowable]) -> None:
    story.append(P("Contents", "H1X"))
    toc_rows = [
        ["Section", "Page"],
        ["Executive Summary", "2"],
        ["1. Introduction: IPO concept, rationale and methodology", "4"],
        ["2. Regulatory framework and IPO process", "5"],
        ["3. Company profile and business model", "6"],
        ["4. Industry and competitive landscape", "7"],
        ["5. The Hyundai Motor India IPO", "8"],
        ["6. Financial performance, FY2024–FY2026", "9–11"],
        ["7. Valuation and peer comparison", "12"],
        ["8. Listing and subsequent share performance", "13"],
        ["9. SWOT analysis", "14"],
        ["10. Risk assessment", "15"],
        ["11. Findings, conclusion and student learning", "16"],
        ["References and source register", "17–18"],
    ]
    story.append(make_table(toc_rows, [CONTENT_W-42, 42], numeric_cols={1}))
    story.append(Spacer(1, 10))
    story.append(subhead("List of exhibits"))
    exhibit_rows = [
        ["Exhibit", "Page"],
        ["Table 1 — IPO chronology", "5"],
        ["Table 2 — Offer summary and proceeds", "8"],
        ["Table 3 — Consolidated income-statement summary", "9"],
        ["Figure 1 — Revenue and PAT trend", "9"],
        ["Table 4 — Balance sheet and ratio summary", "10"],
        ["Figure 2 — Assets, equity and liabilities", "10"],
        ["Table 5 — Operating performance", "11"],
        ["Figure 3 — Margins and ROE", "11"],
        ["Figure 4 — FY2026 domestic mix", "11"],
        ["Table 6 — IPO-era peer valuation", "12"],
        ["Table 7 — Dated valuation and return summary", "13"],
        ["Figure 5 — Price journey", "13"],
        ["Table 8 — SWOT matrix", "14"],
        ["Table 9 — Risk register", "15"],
    ]
    story.append(make_table(exhibit_rows, [CONTENT_W-42, 42], numeric_cols={1}, font="TableBodySmall"))
    story.append(Spacer(1, 9))
    story.append(subhead("Abbreviations"))
    story.append(P(
        "ASBA — Application Supported by Blocked Amount; BEV — battery electric vehicle; BRLM — book-running lead manager; "
        "BSE — BSE Limited; CAGR — compound annual growth rate; EPS — earnings per share; FY — financial year ended 31 March; "
        "HMC — Hyundai Motor Company; HMIL — Hyundai Motor India Limited; IPO — initial public offering; MDA — management’s "
        "discussion and analysis; NII — non-institutional investor; NSE — National Stock Exchange of India; OFS — offer for sale; "
        "PAT — profit after tax; P/B — price-to-book; P/E — price-to-earnings; QIB — qualified institutional buyer; RHP — red herring "
        "prospectus; SEBI — Securities and Exchange Board of India; SUV — sport utility vehicle; UPI — Unified Payments Interface.",
        "SmallX"
    ))
    story.append(PageBreak())


def page_introduction(story: list[Flowable]) -> None:
    story += heading("1", "Introduction", "IPO concept, rationale, research objectives and methodology")
    story.append(subhead("1.1 Meaning of an initial public offering"))
    story.append(P(
        "An initial public offering is the first sale of a company’s equity shares to public investors. In a book-built issue, "
        "a price band is announced and investors bid within it; the final price is discovered from demand. The company or selling "
        "shareholders receive the subscription proceeds, depending on whether the issue includes a fresh issue, an offer for sale, "
        "or both. After allotment, the shares are admitted to trading on a stock exchange. SEBI’s investor material describes this "
        "as a transparent price-discovery mechanism, but it does not guarantee a listing gain or investment return. [20][21]"
    ))
    story.append(subhead("1.2 Why companies undertake IPOs"))
    story.append(P(
        "The academic rationale for an IPO includes access to equity capital, a visible market price, liquidity for existing "
        "shareholders, employee equity incentives, broader ownership and stronger external disclosure discipline. A fresh issue can "
        "reduce dependence on debt and fund expansion. An OFS, by contrast, is primarily a shareholder-liquidity and ownership-dilution "
        "event: the issuer does not receive the sale proceeds. Listing also creates costs—regulatory compliance, investor relations, "
        "market scrutiny and the risk that short-term price movements distract from operating decisions."
    ))
    story.append(subhead("1.3 Research objectives and questions"))
    story += [
        bullet("Explain the Indian IPO process and the respective roles of SEBI, stock exchanges, issuers and intermediaries."),
        bullet("Evaluate HMIL’s business, products, industry position and competitive advantages."),
        bullet("Reconstruct the offer terms, chronology, subscription and use of proceeds."),
        bullet("Analyse three years of audited revenue, profit, assets, liabilities, margins and returns."),
        bullet("Calculate EPS-based P/E and book-value-based P/B multiples and compare them with IPO-era peers."),
        bullet("Assess listing-day and subsequent price performance against the original issue price."),
        bullet("Present SWOT and risk analysis, followed by findings and learning outcomes for students."),
    ]
    story.append(subhead("1.4 Scope, sources and method"))
    story.append(P(
        "The study covers FY2024–FY2026, the three audited years available by the research date. FY2024 is the last audited year "
        "at the IPO and is therefore the valuation benchmark. Offer facts come from the SEBI-filed Prospectus, DRHP/RHP, the NSE "
        "Basis of Allotment and the price-band advertisement. Financials come from audited consolidated statements in HMIL’s annual "
        "reports; operating explanations come from the FY2026 MDA. Market prices use dated exchange/lead-manager disclosures rather "
        "than an unverified live quote. Ratios are recalculated from unrounded statement values and rounded only for presentation. [1]–[15]"
    ))
    story.append(callout(
        "Analyst interpretation",
        "The central question is not simply whether the IPO was ‘good’ or ‘bad’. It is whether the offer’s price and structure were "
        "consistent with the company’s operating quality, capital needs and subsequent evidence. That requires separating issuer fundamentals, "
        "offer mechanics, valuation and market sentiment.",
        kind="analysis",
    ))
    story.append(PageBreak())


def page_regulatory(story: list[Flowable]) -> None:
    story += heading("2", "Regulatory Framework and IPO Process", "SEBI, exchanges, intermediaries and investor protection")
    story.append(subhead("2.1 Roles of SEBI and the stock exchanges"))
    story.append(P(
        "SEBI regulates public issues under the Issue of Capital and Disclosure Requirements Regulations. It prescribes disclosure, "
        "price-band, reservation, allotment and post-listing obligations; reviews offer documents; and can issue observations or "
        "directions. SEBI does not guarantee the accuracy of every statement or the commercial merits of an issue. The Prospectus "
        "itself states that SEBI has not recommended or approved the offer. [1][19]"
    ))
    story.append(P(
        "NSE and BSE provide the listing and trading infrastructure. They vet listing eligibility, admit securities, monitor disclosure "
        "and corporate compliance, and operate price-discovery and settlement systems. NSE was HMIL’s designated stock exchange for "
        "the offer; the shares listed on both NSE and BSE. Registrars process applications and allotment, while self-certified syndicate "
        "banks and sponsor banks operate ASBA/UPI mandates. [1][5][21][22]"
    ))
    story.append(subhead("2.2 Typical book-built IPO workflow"))
    process_rows = [
        ["Step", "Activity", "Primary responsibility"],
        ["1", "Due diligence, restatement of financials and preparation of DRHP", "Issuer, auditors, legal counsel, BRLMs"],
        ["2", "SEBI review and observations; RHP filed with RoC", "SEBI, issuer, BRLMs"],
        ["3", "Price band, anchor allocation and public announcement", "Issuer with BRLMs; exchange disclosure"],
        ["4", "Retail/NII/QIB bidding through ASBA and UPI", "Investors, banks, exchange bidding platform"],
        ["5", "Book building, price fixation and basis of allotment", "Issuer, BRLMs, registrar, designated exchange"],
        ["6", "Credit of shares to demat accounts and refunds", "Registrar, depositories, banks"],
        ["7", "Listing, trading and continuing disclosure", "NSE/BSE, issuer, SEBI oversight"],
    ]
    story.append(make_table(process_rows, [34, 232, CONTENT_W-266], font="TableBodySmall"))
    story.append(caption("Table 1A — General process compiled from SEBI, NSE and BSE investor material. [19]–[22]"))
    story.append(subhead("2.3 Current rules relevant to the analysis"))
    story.append(P(
        "SEBI’s May 2025 FAQ describes a price-band spread of 5–20%, announcement of the price band at least two working days before "
        "bidding opens, a 3–7 working-day public issue window, and retail bidding at the cut-off price. For the profitability route, at "
        "least 35% of the net offer is allocated to retail, 15% to non-institutional bidders and not more than 50% to QIBs. One PAN "
        "permits one application. These current rules are used instead of older T+6 listing material. [19]"
    ))
    story.append(subhead("2.4 HMIL’s actual chronology"))
    timeline_rows = [
        ["Date", "Event"],
        ["14 Jun 2024", "Draft RHP filed"],
        ["8 Oct 2024", "RHP and price-band advertisement; band ₹1,865–₹1,960"],
        ["14 Oct 2024", "Anchor investor bidding"],
        ["15–17 Oct 2024", "Public bidding window"],
        ["17 Oct 2024", "Prospectus dated; final price ₹1,960"],
        ["22 Oct 2024", "Listing and trading on NSE and BSE"],
    ]
    story.append(make_table(timeline_rows, [86, CONTENT_W-86], font="TableBodySmall"))
    story.append(caption("Table 1 — IPO chronology. Sources: Prospectus, RHP and NSE Basis of Allotment. [1][3][5]"))
    story.append(PageBreak())


def page_company(story: list[Flowable]) -> None:
    story += heading("3", "Company Profile and Business Model", "From a single-country subsidiary to a listed Indian automotive platform")
    profile_rows = [
        ["Item", "Reported detail"],
        ["Incorporation", "6 May 1996; CIN U29309TN1996PLC035377"],
        ["Promoter", "Hyundai Motor Company, South Korea"],
        ["Registered office", "Irrungattukottai, Sriperumbudur, Tamil Nadu"],
        ["Corporate office", "Gurugram, Haryana"],
        ["Core business", "Manufacture and sale of four-wheeler passenger vehicles and parts, including engines and transmissions"],
        ["IPO-era portfolio", "13 passenger-vehicle models across hatchbacks, sedans, SUVs and battery EVs"],
        ["Post-IPO ownership", "HMC 82.50%; public shareholders 17.50%"],
        ["Listing identifiers", "NSE: HYUNDAI; BSE: 544274"],
    ]
    story.append(make_table(profile_rows, [112, CONTENT_W-112], font="TableBodySmall"))
    story.append(caption("Company profile. Sources: Prospectus and Basis of Allotment. [1][2][5]"))
    story.append(subhead("3.1 Products and customer proposition"))
    story.append(P(
        "At the IPO, HMIL’s portfolio spanned mass-market hatchbacks such as Grand i10 Nios, sedans such as Aura and Verna, and a "
        "broad SUV line-up including Venue, Exter, Creta, Alcazar and Tucson. Electric offerings at the IPO included IONIQ 5; "
        "CRETA Electric was introduced in FY2026. "
        "The proposition combined global Hyundai engineering, localised production, feature-rich vehicles, warranty support and a large "
        "dealer/service network. Creta became the central volume and revenue pillar; this concentration is both a scale advantage and a "
        "product-cycle risk. [2][4][15]"
    ))
    story.append(subhead("3.2 Manufacturing, supply chain and distribution"))
    story.append(P(
        "The Chennai facility had installed capacity of 824,000 units at FY2026, while the Talegaon (Pune) plant added 170,000 units, "
        "taking stated capacity to 994,000 units. HMIL reported 1,508 sales points and 1,671 service points. In FY2024, 78.04% of parts "
        "and materials by purchase value were sourced from India, but related parties supplied 38.28% and the top five suppliers 43.73%. "
        "The HMC royalty agreement specifies 3.5% of defined sales revenue; actual royalty expense was 2.23% of operating revenue in FY2024 "
        "and 2.79% in FY2026. HMIL also paid a ₹10,782.42 crore special dividend to HMC in March 2024, reducing cash available for investment. "
        "The group therefore provides technology and scale while also creating dependency and related-party exposure. [4][15]"
    ))
    story.append(subhead("3.3 Revenue model"))
    mix_rows = [
        ["FY2026 revenue line", "₹ crore", "% of operating revenue"],
        ["Sale of products", indian(64140.424), "90.64%"],
        ["Sale of services", indian(5250.738), "7.42%"],
        ["Other operating revenue", indian(1372.172), "1.94%"],
        ["Revenue from operations", indian(rev[2]), "100.00%"],
    ]
    story.append(make_table(mix_rows, [220, 110, CONTENT_W-330], numeric_cols={1, 2}, font="TableBodySmall"))
    story.append(caption("FY2026 consolidated revenue mix; percentages are analyst calculations from MDA. [15]"))
    story.append(callout(
        "Analyst interpretation",
        "HMIL is principally a vehicle manufacturer, not a recurring-revenue software or service business. Service income is growing and "
        "supports the installed base, but roughly nine-tenths of operating revenue still comes from products. Valuation should therefore "
        "be anchored to unit volumes, average selling prices, product mix, cost discipline and capital intensity.",
        kind="analysis",
    ))
    story.append(PageBreak())


def page_industry(story: list[Flowable]) -> None:
    story += heading("4", "Industry and Competitive Landscape", "A large, growing but increasingly crowded passenger-vehicle market")
    story.append(subhead("4.1 Market size and structural drivers"))
    story.append(P(
        "India is among the world’s largest passenger-vehicle markets. The IPO-era CRISIL report cited domestic PV sales of about "
        "4.2 million units in FY2024 and low vehicle penetration—about 26 cars per 1,000 people—supporting a long-duration growth case. "
        "By FY2026, SIAM data reproduced in HMIL’s MDA reported 46,43,439 domestic PV units, up 7.9%, and PV exports of 905,200 units, "
        "up 17.5%. Growth is supported by financing access, urbanisation, product availability and policy changes, but remains sensitive "
        "to fuel prices, interest rates, household income and exchange rates. [12][15][16]"
    ))
    story.append(subhead("4.2 Competition at the IPO"))
    share_rows = [
        ["OEM", "FY2024 domestic PV share", "Competitive position"],
        ["Maruti Suzuki India", "41.72%", "Scale, distribution, small-car and entry-SUV benchmark"],
        ["Hyundai Motor India", "14.57%", "Second-largest at IPO; broad portfolio and export base"],
        ["Tata Motors", "13.82%", "Design-led portfolio, EVs and SUVs"],
        ["Mahindra & Mahindra", "10.90%", "SUV-led scale and strong utility-vehicle mix"],
        ["Others", "19.00%", "Includes Kia, Toyota and other manufacturers"],
    ]
    story.append(make_table(share_rows, [128, 112, CONTENT_W-240], numeric_cols={1}, font="TableBodySmall"))
    story.append(caption("FY2024 domestic market shares from ACMA/PwC; ICE-only scope. These are dated IPO-era shares, not current rankings. [17]"))
    story.append(subhead("4.3 Competitive dynamics"))
    story.append(P(
        "Maruti’s distribution and cost scale set the industry benchmark. Mahindra’s SUV focus and Tata’s design/EV positioning intensified "
        "competition in the fastest-growing segments. Kia, a Hyundai Motor Group affiliate, competes directly in India while sharing group "
        "technology and governance links. Toyota and new entrants broaden choice. Frequent facelifts, competitive pricing and faster "
        "electrification shorten product cycles and raise the cost of maintaining share. [1][4][15]"
    ))
    story.append(subhead("4.4 Technology and policy transition"))
    story.append(P(
        "FY2026 industry EV penetration reached 3.4%, up from 1.9%, while CNG’s share rose to 21.9%. Petrol remained dominant at 53.0%. "
        "The transition creates opportunities in localised EVs, hybrids, charging and software, but requires investment before equivalent "
        "returns are visible. Safety, emissions, scrappage, localisation and incentive policies can alter product economics. HMIL’s FY2026 "
        "domestic fuel mix was 62.0% petrol, 20.8% diesel, 16.2% CNG and 1.0% EV. [15]"
    ))
    story.append(callout(
        "Analyst interpretation",
        "Industry growth does not automatically produce company growth. HMIL’s FY2026 domestic volumes declined 2.3% while the industry "
        "grew 7.9%, indicating share pressure and product-cycle execution risk. Exports cushioned total volumes, but expose HMIL to "
        "geopolitics, freight, currency and market-access risks.",
        kind="analysis",
    ))
    story.append(PageBreak())


def page_ipo(story: list[Flowable]) -> None:
    story += heading("5", "The Hyundai Motor India IPO", "Offer structure, chronology, proceeds and valuation at issue")
    offer_rows = [
        ["Term", "Final detail"],
        ["Issue type", "100% Book Built Offer for Sale; no fresh issue"],
        ["Seller", "Hyundai Motor Company (promoter selling shareholder)"],
        ["Bidding dates", "15–17 October 2024; anchor bidding 14 October 2024"],
        ["Price band / issue price", "₹1,865–₹1,960 / ₹1,960"],
        ["Shares offered", "142,194,700 equity shares of face value ₹10"],
        ["Final issue size", "₹27,858.747 crore"],
        ["Minimum bid lot", "7 shares; application value ₹13,720 at issue price"],
        ["Employee reservation", "778,400 shares; ₹186 discount; 613,648 shares finally allotted"],
        ["Anchor allocation", "42,424,890 shares at ₹1,960 = ₹8,315.27844 crore"],
        ["Subscription", "1.96x excluding anchor portion"],
        ["Listing", "22 October 2024 on NSE and BSE; NSE designated exchange"],
        ["Ownership after offer", "HMC 82.50%; public 17.50%"],
    ]
    story.append(make_table(offer_rows, [132, CONTENT_W-132], font="TableBodySmall"))
    story.append(caption("Table 2A — Offer summary. Sources: Prospectus and NSE Basis of Allotment. [1][5]"))
    story.append(subhead("5.1 Where the proceeds went"))
    story.append(P(
        "Because the offer contained no fresh issue, HMIL received <b>zero</b> sale proceeds. The economic benefit to the issuer was "
        "listing, public price discovery and a broader shareholder base; the liquidity benefit went to HMC as seller. The final issue size "
        "exceeds the Prospectus cover figure of ₹27,855.683 crore by ₹3.064 crore. The Basis of Allotment confirms the higher final amount "
        "and the employee discount. The cover figure assumed the full 778,400-share employee reservation at the discount; only 613,648 "
        "employee shares were allotted, so the unallotted portion was priced at ₹1,960. The difference is a final-allotment adjustment, "
        "not an additional capital infusion. [1][5]"
    ))
    story.append(subhead("5.2 Valuation at the issue price"))
    valuation_rows = [
        ["Measure", "Calculation", "Result"],
        ["Issue market capitalisation", "812,541,100 shares × ₹1,960", "₹1,59,258.06 crore"],
        ["P/E (FY2024)", "₹1,960 ÷ ₹74.58 EPS", "26.28x"],
        ["P/B (FY2024)", "₹1,960 ÷ ₹131.26 BVPS", "14.93x"],
        ["Market cap / revenue (FY2024)", "Issue market cap ÷ ₹69,829.06 crore", "2.28x"],
        ["Premium to peer average P/E", "26.28x ÷ 23.57x − 1", "11.50%"],
    ]
    story.append(make_table(valuation_rows, [150, 220, CONTENT_W-370], numeric_cols={2}, font="TableBodySmall"))
    story.append(caption("Table 2B — Issue valuation. Analyst calculations; peer average as disclosed in the price-band advertisement. [4]"))
    story.append(callout(
        "Analyst interpretation",
        "The IPO achieved listing and promoter liquidity but did not solve a capital shortage at HMIL. Its success should therefore be judged "
        "on disclosure quality, price discovery, long-term operating delivery and liquidity—not on a first-day pop. The offer’s full valuation "
        "left limited room for earnings disappointment.",
        kind="analysis",
    ))
    story.append(PageBreak())


def page_financial_income(story: list[Flowable], charts: dict[str, str]) -> None:
    story += heading("6", "Financial Performance I — Income Statement", "Audited consolidated Ind AS figures; ₹ crore unless stated")
    rows = [["Metric", "FY2024", "FY2025", "FY2026", "FY25 growth", "FY26 growth"]]
    for key in ["Revenue from operations", "Total income", "Profit before tax", "Profit for the year / PAT", "EPS (₹)"]:
        vals = FIN[key]
        if key == "EPS (₹)":
            g25 = (eps[1]/eps[0]-1)*100
            g26 = (eps[2]/eps[1]-1)*100
        else:
            g25 = (vals[1]/vals[0]-1)*100
            g26 = (vals[2]/vals[1]-1)*100
        rows.append([key, indian(vals[0]), indian(vals[1]), indian(vals[2]), pct(g25, 2, True), pct(g26, 2, True)])
    rows += [
        ["PAT / revenue", *[pct(v) for v in net_margin], "—", "—"],
        ["EBITDA margin (company-defined)", *[pct(v) for v in ebitda_margin], "—", "—"],
    ]
    story.append(make_table(rows, [156, 76, 76, 76, 56, CONTENT_W-440], numeric_cols={1, 2, 3, 4, 5}, font="TableBodySmall"))
    story.append(caption("Table 3 — Consolidated income-statement summary. Sources: audited annual-report statements; growth and margins are analyst calculations. [10][13][14][15]"))
    add_image(story, charts["revenue_pat"], width=CONTENT_W, height=62*mm)
    story.append(caption("Figure 1 — Revenue from operations and PAT, FY2024–FY2026. Revenue was stable; profit declined in both years."))
    story.append(subhead("6.1 What the numbers show"))
    story.append(P(
        "Revenue fell 0.91% in FY2025 and recovered 2.27% in FY2026, but remained only 1.34% above FY2024. Over the two years, revenue "
        "CAGR was approximately 0.67%, while PAT CAGR was −5.33%. The divergence reflects margin pressure rather than a collapse in "
        "sales. PAT declined 6.93% in FY2025 and 3.70% in FY2026; EPS fell from ₹74.58 to ₹66.85 because the share count was unchanged "
        "after the IPO. [10][13][14]"
    ))
    story.append(P(
        "Management attributed FY2026 pressure to lower domestic product-enhancement activity, fixed overheads during Pune capacity "
        "stabilisation, higher employee costs, freight and warranty expenses. Material-cost efficiency and exports partly offset these "
        "pressures. The effective tax rate was broadly stable, so the earnings decline was operational rather than a one-off tax shock. [15]"
    ))
    story.append(callout(
        "Reported fact versus interpretation",
        "<b>Fact:</b> revenue grew 2.27% in FY2026 while PAT fell 3.70%. <b>Interpretation:</b> HMIL entered the IPO with strong margins, "
        "but post-listing earnings sensitivity to product mix, competition and new-capacity costs was higher than the flat revenue line suggests.",
        kind="analysis",
    ))
    story.append(PageBreak())


def page_financial_balance(story: list[Flowable], charts: dict[str, str]) -> None:
    story += heading("6", "Financial Performance II — Balance Sheet", "Financial strength, capital allocation and ratio trends")
    rows = [["Metric", "FY2024", "FY2025", "FY2026"]]
    for key in ["Total assets", "Total equity", "Total liabilities", "Borrowings", "Cash and bank balances"]:
        rows.append([key, *[indian(v) for v in FIN[key]]])
    rows += [
        ["BVPS (₹)", *[indian(v) for v in bvps]],
        ["Current ratio", *[multiple(v) for v in current_ratio]],
        ["Borrowings / equity", *[pct(v) for v in debt_equity]],
        ["Average-equity ROE", *[pct(v) for v in roe]],
    ]
    story.append(make_table(rows, [190, 100, 100, CONTENT_W-390], numeric_cols={1, 2, 3}, font="TableBodySmall"))
    story.append(caption("Table 4 — Balance-sheet and ratio summary. Borrowings exclude lease liabilities. FY2024 ROE uses closing equity as the denominator because opening FY2024 equity is outside this report’s scope. [10][13][14]"))
    add_image(story, charts["balance_sheet"], width=CONTENT_W, height=58*mm)
    story.append(caption("Figure 2 — Assets financed by equity and liabilities. Equity growth and low borrowings reduced balance-sheet leverage."))
    story.append(subhead("6.2 Balance-sheet interpretation"))
    story.append(P(
        "Total assets increased from ₹26,349.25 crore to ₹34,404.26 crore, while equity increased from ₹10,665.66 crore to ₹20,015.02 crore. "
        "Assets grew 14.22% in FY2025 and 14.31% in FY2026; equity grew 52.79% and 22.82%, while liabilities fell 12.00% before rising 4.26%. "
        "The change reflects retained earnings, the pre-IPO special-dividend context and subsequent capital formation. FY2026 PPE rose to "
        "₹12,290.72 crore as the Pune plant was commissioned; capital work-in-progress fell to ₹725.30 crore. This is a transition from "
        "construction to productive assets, not evidence by itself of returns on those assets. [13][15]"
    ))
    story.append(P(
        "Liquidity remains strong. Cash and bank balances were ₹10,551.98 crore and borrowings ₹996.50 crore at FY2026, giving borrowings/equity "
        "of 4.98%. The current ratio improved from 1.24x to 1.56x on consolidated figures. A low debt burden provides resilience, but a large "
        "cash balance also raises capital-allocation questions: funds must earn adequate returns through expansion, dividends or debt reduction."
    ))
    story.append(callout(
        "Analyst interpretation",
        "HMIL’s balance sheet is a strategic cushion: it can fund product and capacity investment without relying heavily on external debt. "
        "The key analytical issue is no longer solvency but returns on the enlarged asset base. Rising assets and equity should translate into "
        "future cash generation; otherwise ROE will continue to compress.",
        kind="analysis",
    ))
    story.append(PageBreak())


def page_financial_operations(story: list[Flowable], charts: dict[str, str]) -> None:
    story += heading("6", "Financial Performance III — Operations and Quality", "Volumes, mix, costs, controls and cash generation")
    op_rows = [
        ["Operating metric", "FY2025", "FY2026", "Change"],
        ["Total sales (units)", "762,052", "775,031", "+1.7%"],
        ["Domestic sales (units)", "598,666", "584,906", "−2.3%"],
        ["Export sales (units)", "163,386", "190,125", "+16.4%"],
        ["Overall ASP (₹)", "771,301", "783,825", "+1.6%"],
        ["Domestic ASP (₹)", "767,230", "771,927", "+0.6%"],
        ["Export ASP (₹)", "786,218", "820,427", "+4.4%"],
        ["Installed capacity (units)", "—", "994,000", "—"],
    ]
    story.append(make_table(op_rows, [190, 92, 92, CONTENT_W-374], numeric_cols={1, 2, 3}, font="TableBodySmall"))
    story.append(caption("Table 5 — Operating performance. FY2026 changes are reported or calculated from MDA volumes/ASPs. [15]"))
    add_image(story, charts["margins_roe"], width=CONTENT_W, height=45*mm)
    story.append(caption("Figure 3 — Net margin, company-defined EBITDA margin and average-equity ROE. ROE uses consolidated equity; EBITDA uses MDA’s definition."))
    add_image(story, charts["operating_mix"], width=CONTENT_W, height=34*mm)
    story.append(caption("Figure 4 — FY2026 domestic body-type and fuel mix. SUV dependence remains high; EV share is still small. [15]"))
    story.append(subhead("6.3 Quality of earnings and controls"))
    story.append(P(
        "FY2026 royalty expense was ₹1,975.43 crore (2.79% of operating revenue), warranty and extended-warranty provision ₹657.16 crore, "
        "and employee benefits ₹2,747.44 crore. These are recurring economic costs, not extraordinary items. The auditor gave an adequate/effective "
        "internal-financial-controls opinion, but disclosed Rule 11(g) audit-trail exceptions at the holding company and certain subsidiaries. "
        "The opinion and the exceptions should both be noted. [13][15]"
    ))
    story.append(callout(
        "Definition caution",
        "MDA reports FY2026 EBITDA of ₹8,598.5 crore and a 12.15% margin, reconciled to revenue rather than total income. A simple PBT-plus-D&A "
        "calculation gives a different figure. This report uses the company-defined EBITDA only where labelled and does not mix definitions.",
        kind="note",
    ))
    story.append(PageBreak())


def page_valuation(story: list[Flowable]) -> None:
    story += heading("7", "Valuation and Peer Comparison", "IPO-era multiples, formulas and interpretation")
    story.append(subhead("7.1 Method and formulas"))
    story.append(P(
        "P/E measures price per share divided by earnings per share; P/B measures price divided by book value per share. For consistency, "
        "the peer table uses 4 October 2024 closing prices and FY2024 financials disclosed in the RHP price-band advertisement. HMIL is shown "
        "at its issue price. These are <b>historical IPO-era comparisons</b>, not current trading multiples. [4]"
    ))
    peer_rows = [["Company", "Price (₹)", "FY24 EPS (₹)", "P/E (x)", "FY24 NAV/share (₹)", "P/B (x)"]]
    for name, price, earnings, nav, pe in PEERS:
        peer_rows.append([name, indian(price), indian(earnings), multiple(pe), indian(nav), multiple(price/nav)])
    story.append(make_table(peer_rows, [142, 70, 72, 54, 92, CONTENT_W-430], numeric_cols={1, 2, 3, 4, 5}, font="TableBodySmall"))
    story.append(caption("Table 6 — IPO-era peer valuation at 4 October 2024. Peer P/Es as disclosed; P/B values are analyst calculations from RHP price and NAV. Tata Motors and M&M are diversified groups. [4]"))
    story.append(subhead("7.2 What the peer comparison says"))
    story.append(P(
        "HMIL’s 26.28x P/E was below Maruti’s 29.38x and M&M’s 29.96x, but above Tata Motors’ 11.36x. The arithmetic peer average was "
        "23.57x, so HMIL traded at an 11.50% premium to that average. On P/B, however, HMIL’s 14.93x was far above the peer range of "
        "approximately 4.20x–5.08x. This is consistent with HMIL’s much higher FY2024 ROE (56.82% as disclosed in the RHP) and asset-light "
        "working-capital profile, but it also means that declines in ROE can compress the valuation multiple. [4]"
    ))
    story.append(subhead("7.3 HMIL valuation across dated reference points"))
    val_rows = [
        ["Reference point", "Price (₹)", "EPS basis", "P/E (x)", "BVPS (₹)", "P/B (x)"],
        ["Issue — 17 Oct 2024", indian(ISSUE_PRICE), "FY24 ₹74.58", multiple(ISSUE_PE), indian(bvps[0]), multiple(ISSUE_PB)],
        ["NSE listing — 22 Oct 2024", indian(LIST_NSE), "FY24 ₹74.58", multiple(LIST_PE), indian(bvps[0]), multiple(LIST_PB)],
        ["FY25 close — 31 Mar 2025", indian(CLOSE_FY25), "FY25 ₹69.41", multiple(FY25_PE), indian(bvps[1]), multiple(FY25_PB)],
        ["FY26 close — 30 Mar 2026", indian(CLOSE_FY26), "FY26 ₹66.85", multiple(FY26_PE), indian(bvps[2]), multiple(FY26_PB)],
    ]
    story.append(make_table(val_rows, [150, 66, 88, 54, 70, CONTENT_W-428], numeric_cols={1, 3, 4, 5}, font="TableBodySmall"))
    story.append(caption("Table 7A — Dated HMIL valuation. P/B rises as accumulated earnings lift book value, even while the price falls."))
    story.append(P(
        "Reconciliation note: J.P. Morgan’s track record reports FY2026 P/E of 25.54x. The audited EPS calculation is "
        "₹1,778 ÷ ₹66.85 = 26.60x; this report uses the reproducible figure and flags the difference. [6][13]", "SmallX"
    ))
    story.append(callout(
        "Analyst interpretation",
        "At the FY2026 reference price, HMIL’s P/E was 26.60x on lower EPS than at IPO, while P/B was 7.22x on a much larger book base. "
        "The P/E therefore did not de-rate despite weaker earnings because the price fell less than EPS. This illustrates why P/E and P/B must "
        "be read together with ROE and capital allocation, not in isolation.",
        kind="analysis",
    ))
    story.append(PageBreak())


def page_listing(story: list[Flowable], charts: dict[str, str]) -> None:
    story += heading("8", "Listing and Subsequent Share Performance", "Issue price versus listing close and later dated observations")
    story.append(subhead("8.1 Listing-day outcome"))
    story.append(P(
        "HMIL opened at ₹1,934 on NSE, 1.33% below the issue price, and closed at ₹1,819.60, a 7.16% decline. On BSE it opened at ₹1,931 "
        "and closed at ₹1,820.40, down 7.12%. The weak debut occurred despite a 1.96x subscription excluding the anchor portion. Contemporaneous "
        "reporting linked the reaction to valuation concerns and near-term auto-sector slowing; the report treats these as market commentary, "
        "not audited facts. [5][8][9]"
    ))
    perf_rows = [
        ["Reference point", "Date", "Close (₹)", "Return vs issue"],
        ["Issue price", "17 Oct 2024", indian(ISSUE_PRICE), "0.00%"],
        ["NSE listing close", "22 Oct 2024", indian(LIST_NSE), pct((LIST_NSE/ISSUE_PRICE-1)*100)],
        ["30-day close", "30th calendar day", indian(CLOSE_30D), pct((CLOSE_30D/ISSUE_PRICE-1)*100)],
        ["90-day close", "90th calendar day", indian(CLOSE_90D), pct((CLOSE_90D/ISSUE_PRICE-1)*100)],
        ["FY2025 year-end", "31 Mar 2025", indian(CLOSE_FY25), pct((CLOSE_FY25/ISSUE_PRICE-1)*100)],
        ["FY2026 year-end", "30 Mar 2026", indian(CLOSE_FY26), pct((CLOSE_FY26/ISSUE_PRICE-1)*100)],
    ]
    story.append(make_table(perf_rows, [150, 116, 90, CONTENT_W-356], numeric_cols={2, 3}, font="TableBodySmall"))
    story.append(caption("Table 7 — Dated price performance. Returns are price-only and exclude dividends, taxes and transaction costs. 31 March 2026 was a market holiday, so the last trading close is 30 March. [6][7][8]"))
    add_image(story, charts["price_journey"], width=CONTENT_W, height=61*mm)
    story.append(caption("Figure 5 — Price journey from issue to FY2026 year-end. The dashed line is the ₹1,960 issue price."))
    story.append(subhead("8.2 Subsequent performance and ownership"))
    story.append(P(
        "The FY2026 close was 2.29% below the NSE listing close and 9.29% below issue. J.P. Morgan’s track-record report states that QIB "
        "holdings increased from 13.14% at the issue to 15.12% at FY2026 and that the shares were frequently traded. This suggests institutional "
        "ownership and liquidity persisted, but it does not establish that the original issue price was justified. [6]"
    ))
    story.append(callout(
        "Data-date disclosure",
        "The last market observation used is 30 March 2026 at ₹1,778.00. An intraday NSE snapshot from 7 December 2026 was not treated as an "
        "official closing price and is excluded. This report therefore makes no claim about the share price on the research date.",
        kind="note",
    ))
    story.append(PageBreak())


def page_swot(story: list[Flowable]) -> None:
    story += heading("9", "SWOT Analysis", "Internal capabilities and external conditions")
    swot_rows = [
        ["Strengths", "Weaknesses"],
        [
            "• Scaled Indian passenger-vehicle franchise with 13 models at IPO.<br/>• Strong brand, dealer and service network.<br/>• Export platform and localised manufacturing.<br/>• Low borrowings and large cash buffer.<br/>• SUV-led mix with high average selling prices.<br/>• Access to Hyundai Motor Group technology and platforms.",
            "• Domestic volumes declined in FY2026 while industry grew.<br/>• Dependence on Creta and SUV demand.<br/>• Related-party royalty, sourcing and technology dependencies.<br/>• Slower product enhancement than competitors, per MDA.<br/>• EV share remained only 1.0% of FY2026 domestic units.<br/>• New-plant fixed costs pressured margins.",
        ],
        ["Opportunities", "Threats"],
        [
            "• Growing passenger-vehicle market and low penetration.<br/>• Capacity expansion to 994,000 units and planned further growth.<br/>• Export demand from Asia, Africa and Latin America.<br/>• Premiumisation and feature-rich SUVs.<br/>• Localised EVs, hybrids and connected services.<br/>• Policy support for manufacturing and cleaner mobility.",
            "• Intensifying competition from Maruti, M&M, Tata, Kia and Toyota.<br/>• Price discounts and commodity/freight inflation.<br/>• Geopolitical and export-market disruption.<br/>• Rapid EV transition and technology obsolescence.<br/>• Regulation on safety, emissions, localisation and data.<br/>• Valuation compression if ROE and margins continue to fall.",
        ],
    ]
    tbl = make_table(swot_rows, [CONTENT_W/2, CONTENT_W/2], font="TableBodySmall", paddings=(8, 8, 7, 7))
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), TEAL_DARK),
        ("BACKGROUND", (1, 0), (1, 0), NAVY),
        ("BACKGROUND", (0, 2), (0, 2), HexColor("#B77A00")),
        ("BACKGROUND", (1, 2), (1, 2), RED),
        ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.45, LINE),
    ]))
    story.append(tbl)
    story.append(caption("Table 8 — SWOT matrix. Evidence is drawn from company disclosures and dated industry sources; implications are analyst judgement. [1][4][10]–[17]"))
    story.append(subhead("9.1 Strategic implications"))
    story.append(P(
        "The strengths are tangible: scale, distribution, localisation and balance-sheet capacity. The weaknesses are equally concrete: "
        "domestic share pressure, product concentration and group dependency. The central strategic task is to convert new capacity and "
        "technology investment into profitable volume growth without returning to discount-led competition. Exports provide a useful hedge, "
        "but cannot fully offset domestic weakness if product cycles remain slow."
    ))
    story.append(P(
        "The opportunity set is supported by market growth, premiumisation and the transition to alternative powertrains. The threat is "
        "that competitors may monetise those trends faster. A SWOT is not a forecast; it identifies the variables that management and students "
        "should monitor—monthly volumes, ASPs, discounts, market share, EV mix, capacity utilisation, royalty expense and return on the enlarged asset base."
    ))
    story.append(callout(
        "Analyst interpretation",
        "HMIL’s SWOT describes a strong business facing an execution test. The listed equity’s attractiveness depends not only on the brand’s "
        "strength but also on whether capital allocation and product renewal restore growth in earnings per share.",
        kind="analysis",
    ))
    story.append(PageBreak())


def page_risks(story: list[Flowable]) -> None:
    story += heading("10", "Risk Assessment", "Business, financial, industry and regulatory risks")
    risk_rows = [
        ["Risk", "Evidence / transmission", "Assessment"],
        ["Competition and product cycle", "Frequent launches and discounts can reduce volume, ASP and margin. FY2026 domestic units fell 2.3% while industry grew 7.9%. [15]", "High and already visible"],
        ["Product and SUV concentration", "SUVs were 68.3% of FY2026 domestic units; Creta is a central volume pillar. A weak model cycle has portfolio-wide impact. [15]", "High"],
        ["Group and related-party dependency", "Royalty agreement, HMC technology/export access and group sourcing create conflicts and cost-policy exposure. FY2024 related parties supplied 38.28% of parts/materials. [4]", "High structural risk"],
        ["Supplier concentration and disruption", "Top five suppliers accounted for 43.73% of FY2024 parts/materials purchase cost; imported content and logistics add exposure. [4]", "Medium–high"],
        ["Export and geopolitical risk", "Exports were 24.53% of FY2026 units; freight, currency, market access and regional conflict can interrupt demand. [15]", "Medium–high"],
        ["Capital expenditure and under-utilisation", "Pune added 170,000 units; fixed costs rose during stabilisation. Returns depend on utilisation and product mix. [15]", "Medium"],
        ["Regulatory and technology transition", "Safety, emissions, EV, localisation and data rules require continuing investment; penalties or recalls can impair reputation. [15]", "Medium–high"],
        ["Governance / financial reporting", "Internal controls were rated adequate/effective, but FY2026 audit-trail exceptions were disclosed. [13]", "Monitor remediation"],
        ["Valuation and market risk", "A high issue multiple leaves the share price sensitive to earnings downgrades, sector sentiment and liquidity. [4]", "High at issue"],
    ]
    story.append(make_table(risk_rows, [112, 278, CONTENT_W-390], font="TableBodySmall", paddings=(5, 5, 4, 4)))
    story.append(caption("Table 9 — Risk register. Ratings are qualitative analyst judgement, not a probability model."))
    story.append(subhead("10.1 Risk interdependencies"))
    story.append(P(
        "These risks are correlated. A slower product cycle can lower utilisation, increase discounts and weaken pricing power; higher input "
        "and royalty costs then compress margins; weaker earnings can reduce ROE and the market’s willingness to pay a premium multiple. "
        "Export growth can offset volume but adds currency and geopolitical exposure. The board’s risk framework should therefore be assessed "
        "at the portfolio level rather than as a list of independent items."
    ))
    story.append(subhead("10.2 Governance and mitigation"))
    story.append(P(
        "HMIL discloses a structured risk-management process, scenario planning, localisation, cost optimisation and a expanding product pipeline. "
        "Those measures are credible responses, but they do not eliminate the underlying risks. Students should look for evidence of execution: "
        "sustained domestic share, stable net margin, improved capacity utilisation, successful EV launches and closure of audit-trail exceptions. [15]"
    ))
    story.append(callout(
        "No recommendation",
        "The risk assessment is intended to explain the investment debate, not to prescribe an action. A full investment decision would require "
        "current prices, updated peer multiples, portfolio suitability and independent financial advice.",
        kind="note",
    ))
    story.append(PageBreak())


def page_findings(story: list[Flowable]) -> None:
    story += heading("11", "Findings, Conclusion and Student Learning", "What the HMIL IPO case teaches")
    story.append(subhead("11.1 Principal findings"))
    findings = [
        "<b>The offer was structurally an OFS.</b> HMIL raised no fresh capital; HMC monetised 17.50% of the company and retained 82.50%. [1][5]",
        "<b>The issue was large and fully priced.</b> Final size was ₹27,858.747 crore; P/E was 26.28x and P/B 14.93x on FY2024 figures. [4][5]",
        "<b>Listing did not validate the price immediately.</b> NSE closed 7.16% below issue on day one; later dated closes also remained below issue. [6][8]",
        "<b>Revenue resilience masked earnings pressure.</b> FY2026 revenue grew 2.27%, but PAT fell 3.70% and net margin declined to 7.68%. [10][13][14]",
        "<b>Exports supported volume, not enough profit.</b> Export units grew 16.4% in FY2026 while domestic units fell 2.3%. [15]",
        "<b>The balance sheet strengthened.</b> Equity reached ₹20,015.02 crore and borrowings were under ₹1,000 crore, supporting continued investment. [13]",
        "<b>Valuation must be read with ROE.</b> High book multiples were supported by high initial returns; declining ROE makes that support less secure. [4][13]",
        "<b>Execution is now the key variable.</b> Product renewal, utilisation, cost control and EV transition matter more than the listing ceremony.",
    ]
    for i, text in enumerate(findings, 1):
        story.append(P(f"<b>{i}.</b> {text}", "BodyTight"))
    story.append(subhead("11.2 Conclusion"))
    story.append(P(
        "Hyundai Motor India’s IPO was a landmark transaction in Indian capital markets: it brought a scaled, profitable automotive subsidiary "
        "to public ownership and created a transparent market price. It was not, however, a capital-raising event for the operating company. "
        "The offer’s valuation assumed that HMIL could sustain high margins and productive growth. FY2025 and FY2026 evidence shows a more "
        "difficult operating environment, with flat revenue, lower profit and domestic share pressure, even as the balance sheet remained strong."
    ))
    story.append(P(
        "The correct academic conclusion is therefore balanced. The company possessed real strengths and the IPO achieved listing and liquidity, "
        "but the issue price left limited room for error. Subsequent underperformance against the issue price reflects the interaction of "
        "valuation, competition and execution—not a single cause. No buy/sell recommendation follows from this analysis."
    ))
    story.append(subhead("11.3 Learning outcomes for students"))
    story += [
        bullet("Distinguish a fresh issue from an OFS and trace who actually receives the proceeds."),
        bullet("Read a Prospectus/RHP for offer terms, risk factors, related-party arrangements and valuation KPIs."),
        bullet("Build a three-year financial analysis from audited consolidated statements, not secondary summaries."),
        bullet("Calculate growth, margins, current ratio, debt/equity, ROE, EPS, BVPS, P/E and P/B with consistent definitions."),
        bullet("Separate company fundamentals from market sentiment and avoid treating listing gains as the sole success metric."),
        bullet("Disclose data dates, source limitations and the difference between reported facts and analyst judgement."),
    ]
    story.append(PageBreak())

# ---------------------------------------------------------------------------
# References
# ---------------------------------------------------------------------------
REFERENCES = [
    (1, "Hyundai Motor India Limited. Prospectus dated 17 October 2024. SEBI filing.", "https://www.sebi.gov.in/sebi_data/attachdocs/oct-2024/1729225003827.pdf"),
    (2, "Hyundai Motor India Limited. Draft Red Herring Prospectus dated 14 June 2024.", "https://www.hyundai.com/content/dam/hyundai/in/en/data/investor-relations/HMILDRHP.pdf"),
    (3, "Hyundai Motor India Limited. Red Herring Prospectus dated 8 October 2024.", "https://www.hyundai.com/content/dam/hyundai/in/en/data/investor-relations/material-documents/RHP.pdf"),
    (4, "Hyundai Motor India Limited. Price-band advertisement dated 8 October 2024. Citi / book-running lead manager.", "https://www.citigroup.com/rcs/citigpa/storage/public/India/regulatory-disclosures/hyundai-motor-india-limited-price-band-ad.pdf"),
    (5, "Hyundai Motor India Limited. Basis of Allotment, October 2024. NSE archive.", "https://nsearchives.nseindia.com/web/sites/default/files/inline-files/BOA_HUYNDAI.pdf"),
    (6, "J.P. Morgan India. Hyundai Motor India Limited track-record report, updated 20 May 2026.", "https://indiaipo.jpmorgan.com/content/dam/jpm/india-private-limited/documents/hyundai-track-record.pdf"),
    (7, "Morgan Stanley India. Hyundai Motor India offer-document / post-listing report.", "https://www.morganstanley.com/content/dam/msdotcom/en/indiaofferdocuments/pdfs/hyundai.pdf"),
    (8, "Moneycontrol. ‘Hyundai Motor India disappoints investors on debut, shares decline 7%’, 22 October 2024.", "https://www.moneycontrol.com/news/business/markets/hyundai-motor-india-disappoint-investors-on-debut-shares-decline-7-12848011.html"),
    (9, "Reuters. ‘Hyundai Motor India drops 7% on debut after country’s biggest IPO’, 22 October 2024.", "https://www.reuters.com/business/autos-transportation/hyundai-indias-shares-fall-13-debut-trade-after-record-33-bln-ipo-2024-10-22/"),
    (10, "Hyundai Motor India Limited. 28th Annual Report, FY2023–24, September 2024.", "https://www.hyundai.com/content/dam/hyundai/in/en/data/investor-relations/annual-report/Annual-Report-FY-23-24.pdf"),
    (11, "Hyundai Motor India Limited. 29th Annual Report, FY2024–25, 2025.", "https://www.hyundai.com/content/dam/hyundai/in/en/images/investor-relations/annualreports/annual-report2024-25.pdf"),
    (12, "Hyundai Motor India Limited. 30th Annual Report, FY2025–26, 2026.", "https://www.hyundai.com/content/dam/hyundai/in/en/data/investor-relations/annual-report-26.pdf"),
    (13, "Hyundai Motor India Limited. Consolidated Financial Statements FY2025–26, auditor’s report dated 8 May 2026.", "https://www.hyundai.com/content/dam/hyundai/in/en/images/investor-relations/annual-reports/Consolidated-Financial-statements.pdf"),
    (14, "Hyundai Motor India Limited. Consolidated Financial Statements FY2024–25; auditor’s report dated 16 May 2025.", "https://www.hyundai.com/content/dam/hyundai/in/en/images/investor-relations/annualreports/Consolidated-Financial-Report.pdf"),
    (15, "Hyundai Motor India Limited. Management’s Discussion and Analysis, FY2025–26, 2026.", "https://www.hyundai.com/content/dam/hyundai/in/en/images/investor-relations/annual-reports/Management-Discussion-and-Analysis.pdf"),
    (16, "CRISIL MI&A. Industry Report on the Passenger Vehicle Industry in India — Update, September 2024. Commissioned by HMIL.", "https://www.hyundai.com/content/dam/hyundai/in/en/data/investor-relations/material-documents/Industry-Report-on-the-Passenger-Vehicle-Industry-in-India-CRISIL.pdf"),
    (17, "ACMA / PricewaterhouseCoopers. Annual vehicle industry performance — FY24, April 2024.", "https://www.acma.in/uploads/docmanager/SalesReportFY24.pdf"),
    (18, "GeoJit Securities. Hyundai Motor India Limited report, 15 October 2024.", "https://images.moneycontrol.com/static-mcnews/2024/10/20241015051233_Geo_Hyundai-Motor-India_151024.pdf"),
    (19, "Securities and Exchange Board of India. Initial Public Offerings FAQ, May 2025.", "https://www.sebi.gov.in/sebi_data/faqfiles/may-2025/1747290561386.pdf"),
    (20, "Securities and Exchange Board of India, Investor Education. Book building.", "https://investor.sebi.gov.in/book_building.html"),
    (21, "National Stock Exchange of India. How to invest in an Initial Public Offer, investor guide.", "https://nsearchives.nseindia.com/web/sites/default/files/inline-files/How_to_invest_in_Intial_Public_Offer.pdf"),
    (22, "BSE Limited. About initial public offerings, public-issue overview.", "https://www.bseindia.com/static/publicissues/about-ipo"),
]


def ref_paragraph(ref: tuple[int, str, str]) -> Paragraph:
    n, title, url = ref
    safe_url = url.replace("&", "&amp;")
    return Paragraph(
        f"<b>[{n}]</b> {title}<br/><link href=\"{safe_url}\" color=\"#007C83\">{safe_url}</link>",
        styles["RefX"],
    )


def page_references_1(story: list[Flowable]) -> None:
    story.append(P("References and Source Register", "H1X"))
    story.append(P("All URLs were accessed on 9 December 2026. Official issuer, SEBI and exchange sources are prioritised; secondary sources are used only where identified.", "SmallX"))
    for ref in REFERENCES[:11]:
        story.append(ref_paragraph(ref))
    story.append(PageBreak())


def page_references_2(story: list[Flowable]) -> None:
    story.append(P("References and Source Register (continued)", "H1X"))
    for ref in REFERENCES[11:]:
        story.append(ref_paragraph(ref))
    story.append(Spacer(1, 5))
    story.append(subhead("Source-use notes"))
    story.append(P(
        "Financial statement amounts are converted from ₹ million to ₹ crore by dividing by 10. FY2025 totals follow the signed FY2026 "
        "comparatives (assets ₹30,097.359 crore, equity ₹16,296.465 crore, liabilities ₹13,800.894 crore). Market-share data are dated and "
        "scope-specific. The report does not use an unverified live quote, a target price or a forecast valuation. Full extraction notes and "
        "the calculation register are preserved in `sources/source_notes.md`.", "SmallX"
    ))

# ---------------------------------------------------------------------------
# Build PDF
# ---------------------------------------------------------------------------
def build_pdf(charts: dict[str, str]) -> Path:
    pdf_path = OUT / "Hyundai_Motor_India_IPO_Analysis.pdf"
    doc = BaseDocTemplate(
        str(pdf_path), pagesize=A4,
        leftMargin=LEFT, rightMargin=RIGHT, topMargin=TOP, bottomMargin=BOTTOM,
        title="IPO Analysis and Company Evaluation — Hyundai Motor India Limited",
        author="Jeevan Bagade",
        subject="Hyundai Motor India Limited IPO, financial performance and valuation",
        creator="ReportLab",
    )
    cover_frame = Frame(0, 0, PAGE_W, PAGE_H, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="cover-frame")
    content_frame = Frame(LEFT, BOTTOM, CONTENT_W, CONTENT_H, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="content-frame")
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[cover_frame], onPage=lambda c, d: None),
        PageTemplate(id="content", frames=[content_frame], onPage=content_page),
    ])
    story: list[Flowable] = []
    page_cover(story)
    page_executive_summary(story)
    page_contents(story)
    page_introduction(story)
    page_regulatory(story)
    page_company(story)
    page_industry(story)
    page_ipo(story)
    page_financial_income(story, charts)
    page_financial_balance(story, charts)
    page_financial_operations(story, charts)
    page_valuation(story)
    page_listing(story, charts)
    page_swot(story)
    page_risks(story)
    page_findings(story)
    page_references_1(story)
    page_references_2(story)
    doc.build(story, canvasmaker=NumberedCanvas)
    return pdf_path

# ---------------------------------------------------------------------------
# Editable DOCX companion
# ---------------------------------------------------------------------------
def build_docx(charts: dict[str, str]) -> Path:
    from docx import Document
    from docx.enum.section import WD_SECTION
    from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Inches, Pt, RGBColor

    path = OUT / "Hyundai_Motor_India_IPO_Analysis.docx"
    d = Document()
    sec = d.sections[0]
    sec.page_height = Cm(29.7)
    sec.page_width = Cm(21.0)
    sec.top_margin = Cm(1.9)
    sec.bottom_margin = Cm(1.7)
    sec.left_margin = Cm(1.8)
    sec.right_margin = Cm(1.8)

    normal = d.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10)
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing = 1.08
    for name, size, color in [("Title", 28, "0B1F3A"), ("Heading 1", 18, "0B1F3A"), ("Heading 2", 12, "007C83")]:
        st = d.styles[name]
        st.font.name = "Calibri"
        st.font.size = Pt(size)
        st.font.color.rgb = RGBColor.from_string(color)
        st.font.bold = True

    # Header/footer
    header = sec.header.paragraphs[0]
    header.text = "HYUNDAI MOTOR INDIA LIMITED  |  IPO ANALYSIS"
    header.runs[0].font.size = Pt(8)
    header.runs[0].font.bold = True
    header.runs[0].font.color.rgb = RGBColor.from_string("0B1F3A")
    footer = sec.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = footer.add_run("Academic study • Not investment advice   |   Page ")
    run.font.size = Pt(8)
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    footer._p.append(fld)
    footer.add_run(" of ")
    fld2 = OxmlElement("w:fldSimple")
    fld2.set(qn("w:instr"), "NUMPAGES")
    footer._p.append(fld2)

    def para(text: str, bold_prefix: str | None = None, style: str | None = None) -> None:
        p = d.add_paragraph(style=style)
        if bold_prefix and text.startswith(bold_prefix):
            p.add_run(bold_prefix).bold = True
            p.add_run(text[len(bold_prefix):])
        else:
            p.add_run(text)
        return p

    def bullets(items: Sequence[str]) -> None:
        for item in items:
            p = d.add_paragraph(style="List Bullet")
            p.add_run(item)

    def table(rows: Sequence[Sequence[str]], widths: Sequence[float] | None = None) -> None:
        t = d.add_table(rows=1, cols=len(rows[0]))
        t.style = "Light Shading Accent 1"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for j, val in enumerate(rows[0]):
            t.rows[0].cells[j].text = str(val)
            for r in t.rows[0].cells[j].paragraphs[0].runs:
                r.bold = True
                r.font.color.rgb = RGBColor(255, 255, 255)
            shd = OxmlElement("w:shd")
            shd.set(qn("w:fill"), "0B1F3A")
            t.rows[0].cells[j]._tc.get_or_add_tcPr().append(shd)
        for row in rows[1:]:
            cells = t.add_row().cells
            for j, val in enumerate(row):
                cells[j].text = str(val)
                cells[j].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for r in p.runs:
                        r.font.size = Pt(8.5)
        d.add_paragraph()

    def page() -> None:
        d.add_page_break()

    # Cover
    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(80)
    r = p.add_run("INDIAN EQUITY MARKET STUDY")
    r.bold = True
    r.font.size = Pt(11)
    r.font.color.rgb = RGBColor.from_string("007C83")
    p = d.add_paragraph(style="Title")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run("IPO Analysis and\nCompany Evaluation")
    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("Hyundai Motor India Limited")
    r.bold = True
    r.font.size = Pt(19)
    r.font.color.rgb = RGBColor.from_string("163A5F")
    para("Offer for Sale • October 2024 • NSE: HYUNDAI | BSE: 544274")
    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(18)
    r = p.add_run("Submitted by: JEEVAN BAGADE")
    r.bold = True
    r.font.size = Pt(14)
    r.font.color.rgb = RGBColor.from_string("0B1F3A")
    para("Academic study only. Not investment advice, an offer, or a buy/sell recommendation.")
    page()

    d.add_heading("Executive Summary", level=1)
    para("Hyundai Motor India Limited listed on NSE and BSE on 22 October 2024 after a three-day bidding window. The offer was entirely an Offer for Sale by promoter Hyundai Motor Company: HMIL received no proceeds. Final size was ₹27,858.747 crore at ₹1,960 per share; the offer represented 17.50% of post-offer equity and left HMC with 82.50%. [1][5]")
    para("At the issue, HMIL traded at 26.28x FY2024 EPS and 14.93x FY2024 book value per share. The FY2024 peer average P/E was 23.57x, implying an 11.50% premium. Audited results later showed flat revenue and declining profit: revenue moved from ₹69,829.06 crore in FY2024 to ₹70,763.33 crore in FY2026, while PAT fell from ₹6,060.04 crore to ₹5,431.52 crore. [4][10][13][14]")
    para("The NSE listing close was ₹1,819.60, 7.16% below issue. The 31 March 2025 close of ₹1,707.65 was 12.87% below issue; the 30 March 2026 close of ₹1,778.00 was 9.29% below issue. These are price-only returns and not live quotations. [6][8]")
    bullets([
        "The IPO created public ownership and liquidity but did not inject fresh capital into HMIL.",
        "FY2026 exports grew 16.4% while domestic volumes fell 2.3%; total growth was only 1.7%.",
        "Balance-sheet strength improved: FY2026 equity was ₹20,015.02 crore and borrowings ₹996.50 crore.",
        "IPO success should be judged on fundamentals, price discovery and liquidity, not listing gains alone.",
    ])
    page()

    d.add_heading("Contents", level=1)
    table([
        ["Section", "Page"],
        ["Executive Summary", "2"], ["1. Introduction", "4"], ["2. Regulatory framework and IPO process", "5"],
        ["3. Company profile and business model", "6"], ["4. Industry and competitive landscape", "7"],
        ["5. The Hyundai Motor India IPO", "8"], ["6. Financial performance", "9–11"],
        ["7. Valuation and peer comparison", "12"], ["8. Listing and subsequent performance", "13"],
        ["9. SWOT analysis", "14"], ["10. Risk assessment", "15"],
        ["11. Findings, conclusion and student learning", "16"], ["References", "17–18"],
    ])
    page()

    d.add_heading("1. Introduction", level=1)
    d.add_heading("1.1 Meaning of an IPO", level=2)
    para("An initial public offering is the first sale of a company’s equity shares to public investors. In a book-built issue, a price band is announced and the final price is discovered through bids. A fresh issue brings new capital into the company; an offer for sale transfers existing shares and gives proceeds to the seller. Listing provides tradability and price discovery but does not guarantee returns. [20][21]")
    d.add_heading("1.2 Rationale and objectives", level=2)
    para("Companies undertake IPOs to raise equity capital, create liquidity, reward employees, broaden ownership and improve disclosure discipline. This study evaluates HMIL’s offer structure, business, industry, three-year financial performance, valuation, listing outcome, SWOT and risks.")
    d.add_heading("1.3 Scope and methodology", level=2)
    para("The study uses audited consolidated Ind AS statements for FY2024–FY2026. FY2024 is the IPO valuation benchmark. Offer facts come from the SEBI-filed Prospectus, DRHP/RHP, price-band advertisement and NSE Basis of Allotment. Ratios are recalculated from unrounded values. Market data end on 30 March 2026. Facts and analyst interpretation are explicitly separated.")
    page()

    d.add_heading("2. Regulatory Framework and IPO Process", level=1)
    para("SEBI regulates public issues under the ICDR Regulations, prescribing disclosure, pricing, reservation, allotment and post-listing obligations. It does not guarantee commercial merit. NSE and BSE provide listing, trading and surveillance infrastructure; NSE was HMIL’s designated exchange. Registrars and banks manage allotment, demat credit, refunds and ASBA/UPI mandates. [1][19][21][22]")
    table([
        ["Step", "Activity"], ["1", "Due diligence, restated financials and DRHP"], ["2", "SEBI review and RHP filing"],
        ["3", "Price band, anchor allocation and public announcement"], ["4", "Retail/NII/QIB bidding through ASBA/UPI"],
        ["5", "Book building, price fixation and basis of allotment"], ["6", "Demat credit and refunds"], ["7", "Listing, trading and continuing disclosure"],
    ])
    para("SEBI’s May 2025 FAQ describes a 5–20% price-band spread, at least two working days’ notice before bidding, a 3–7 working-day issue window, retail cut-off bids, profitability-route allocation of at least 35% retail, 15% NII and not more than 50% QIB, and one application per PAN. [19]")
    table([["Date", "HMIL event"], ["14 Jun 2024", "DRHP"], ["8 Oct 2024", "RHP and price band"], ["14 Oct 2024", "Anchor bidding"], ["15–17 Oct 2024", "Public bidding"], ["17 Oct 2024", "Prospectus"], ["22 Oct 2024", "NSE/BSE listing"]])
    page()

    d.add_heading("3. Company Profile and Business Model", level=1)
    para("HMIL was incorporated on 6 May 1996 and is promoted by Hyundai Motor Company. It manufactures and sells four-wheeler passenger vehicles and parts in India and overseas. At the IPO it offered 13 models across hatchbacks, sedans, SUVs and battery EVs. [1][2]")
    para("The portfolio includes Grand i10 Nios, Aura, Verna, Venue, Exter, Creta, Alcazar, Tucson, IONIQ 5 and CRETA Electric. The value proposition combines global engineering, localised production, features, warranty and service. Creta is a central volume pillar, creating both scale and product-cycle concentration.")
    para("FY2026 capacity was 994,000 units: 824,000 at Chennai and 170,000 at Pune. HMIL reported 1,508 sales points and 1,671 service points. In FY2024, related parties supplied 38.28% of parts and materials and the top five suppliers 43.73%, illustrating group dependency and supplier concentration. The royalty agreement specifies 3.5% of defined sales revenue, and HMIL paid a ₹10,782.42 crore special dividend to HMC in March 2024. [4][15]")
    table([["FY2026 revenue line", "₹ crore", "% of operating revenue"], ["Sale of products", "64,140.42", "90.64%"], ["Sale of services", "5,250.74", "7.42%"], ["Other operating revenue", "1,372.17", "1.94%"], ["Total", "70,763.33", "100.00%"]])
    para("Analyst interpretation: HMIL is principally a vehicle manufacturer. Roughly nine-tenths of operating revenue comes from products, so valuation should be anchored to volumes, ASPs, mix, costs and capital intensity rather than a recurring-service narrative.")
    page()

    d.add_heading("4. Industry and Competitive Landscape", level=1)
    para("India is a major global passenger-vehicle market. The IPO-era CRISIL report cited about 4.2 million domestic PV units in FY2024 and about 26 cars per 1,000 people. FY2026 SIAM data in HMIL’s MDA reported 46,43,439 domestic PV units, up 7.9%, and exports of 905,200 units, up 17.5%. [15][16]")
    table([["OEM", "FY2024 domestic PV share"], ["Maruti Suzuki India", "41.72%"], ["Hyundai Motor India", "14.57%"], ["Tata Motors", "13.82%"], ["Mahindra & Mahindra", "10.90%"], ["Others", "19.00%"]])
    para("These ACMA/PwC shares are ICE-only and dated. Maruti leads on scale and distribution; Mahindra on SUVs; Tata on design and EVs; Kia and Toyota add competition. Frequent launches, discounts and electrification raise the cost of maintaining share. [17]")
    para("FY2026 industry EV penetration was 3.4%, CNG share 21.9% and petrol share 53.0%. HMIL’s domestic mix was 62.0% petrol, 20.8% diesel, 16.2% CNG and 1.0% EV. [15]")
    para("Analyst interpretation: HMIL’s domestic units fell 2.3% in FY2026 while the industry grew 7.9%. Industry growth did not automatically translate into company growth; product-cycle execution and share retention are central risks.")
    page()

    d.add_heading("5. The Hyundai Motor India IPO", level=1)
    table([
        ["Term", "Final detail"], ["Type", "100% book-built OFS; no fresh issue"], ["Seller", "Hyundai Motor Company"],
        ["Price band / issue price", "₹1,865–₹1,960 / ₹1,960"], ["Shares", "142,194,700"], ["Final size", "₹27,858.747 crore"],
        ["Lot", "7 shares (₹13,720 at issue price)"], ["Employee reservation", "778,400 shares; ₹186 discount; 613,648 allotted"],
        ["Anchor", "42,424,890 shares = ₹8,315.27844 crore"], ["Subscription", "1.96x excluding anchor"],
        ["Listing", "22 October 2024, NSE and BSE"], ["Post-IPO ownership", "HMC 82.50%; public 17.50%"],
    ])
    para("HMIL received no proceeds because the offer was entirely an OFS. The final size exceeds the Prospectus cover figure of ₹27,855.683 crore by ₹3.064 crore; the Basis of Allotment confirms the final amount and employee discount. [1][5]")
    table([["Issue valuation", "Calculation", "Result"], ["Market capitalisation", "812,541,100 × ₹1,960", "₹1,59,258.06 crore"], ["P/E FY2024", "₹1,960 ÷ ₹74.58", "26.28x"], ["P/B FY2024", "₹1,960 ÷ ₹131.26", "14.93x"], ["Premium to peer P/E", "26.28x ÷ 23.57x − 1", "11.50%"]])
    para("Analyst interpretation: the IPO achieved listing and promoter liquidity, not fresh business capital. Its full valuation left limited room for earnings disappointment.")
    page()

    d.add_heading("6. Financial Performance I — Income Statement", level=1)
    rows = [["Metric", "FY2024", "FY2025", "FY2026"]]
    for key in ["Revenue from operations", "Total income", "Profit before tax", "Profit for the year / PAT", "EPS (₹)"]:
        rows.append([key, *[indian(v) for v in FIN[key]]])
    rows.append(["PAT / revenue", *[pct(v) for v in net_margin]])
    table(rows)
    d.add_picture(str(charts["revenue_pat"]), width=Cm(16.8))
    para("Revenue fell 0.91% in FY2025 and grew 2.27% in FY2026, but was only 1.34% above FY2024. PAT declined 6.93% and 3.70% in those years. FY2024–FY2026 revenue CAGR was approximately 0.67%; PAT CAGR was −5.33%. EPS fell from ₹74.58 to ₹66.85. [10][13][14]")
    para("Management cited lower domestic product enhancement, Pune fixed costs, employee costs, freight and warranty pressure, partly offset by material efficiency and exports. The earnings decline was operational rather than a one-off tax shock. [15]")
    page()

    d.add_heading("6. Financial Performance II — Balance Sheet", level=1)
    rows = [["Metric", "FY2024", "FY2025", "FY2026"]]
    for key in ["Total assets", "Total equity", "Total liabilities", "Borrowings", "Cash and bank balances"]:
        rows.append([key, *[indian(v) for v in FIN[key]]])
    rows += [["BVPS (₹)", *[indian(v) for v in bvps]], ["Current ratio", *[multiple(v) for v in current_ratio]], ["Borrowings / equity", *[pct(v) for v in debt_equity]], ["Average-equity ROE", *[pct(v) for v in roe]]]
    table(rows)
    d.add_picture(str(charts["balance_sheet"]), width=Cm(16.8))
    para("Assets rose to ₹34,404.26 crore and equity to ₹20,015.02 crore by FY2026. PPE rose to ₹12,290.72 crore as Pune was commissioned. Borrowings were ₹996.50 crore and cash plus bank balances ₹10,551.98 crore. Balance-sheet strength improved, but returns on the enlarged asset base now matter more than solvency. [13][15]")
    page()

    d.add_heading("6. Financial Performance III — Operations and Quality", level=1)
    table([["Metric", "FY2025", "FY2026", "Change"], ["Total units", "762,052", "775,031", "+1.7%"], ["Domestic units", "598,666", "584,906", "−2.3%"], ["Export units", "163,386", "190,125", "+16.4%"], ["Overall ASP (₹)", "771,301", "783,825", "+1.6%"], ["Capacity (units)", "—", "994,000", "—"]])
    d.add_picture(str(charts["margins_roe"]), width=Cm(16.8))
    d.add_picture(str(charts["operating_mix"]), width=Cm(16.8))
    para("FY2026 royalty expense was ₹1,975.43 crore, warranty provision ₹657.16 crore and employee benefits ₹2,747.44 crore. The auditor rated internal financial controls adequate/effective but disclosed audit-trail exceptions. [13][15]")
    para("Definition caution: MDA’s ₹8,598.5 crore EBITDA and 12.15% margin are company-defined and reconcile to revenue. The report does not mix this with a PBT-plus-D&A calculation.")
    page()

    d.add_heading("7. Valuation and Peer Comparison", level=1)
    para("The peer table uses 4 October 2024 prices and FY2024 financials from the RHP price-band advertisement. HMIL is shown at issue price. These are historical IPO-era comparisons, not current multiples. [4]")
    rows = [["Company", "Price ₹", "EPS ₹", "P/E", "NAV ₹", "P/B"]]
    for name, price, earnings, nav, pe in PEERS:
        rows.append([name, indian(price), indian(earnings), multiple(pe), indian(nav), multiple(price/nav)])
    table(rows)
    para("HMIL’s P/E was below Maruti and M&M but above Tata. The 11.50% premium to the peer average required confidence in margins and product renewal. P/B of 14.93x was far above peers, consistent with high initial ROE but vulnerable if returns declined.")
    table([["Reference", "Price ₹", "EPS basis", "P/E", "P/B"], ["Issue", "1,960.00", "FY24", "26.28x", "14.93x"], ["NSE listing", "1,819.60", "FY24", "24.40x", "13.86x"], ["FY25 close", "1,707.65", "FY25", "24.60x", "8.51x"], ["FY26 close", "1,778.00", "FY26", "26.60x", "7.22x"]])
    para("Analyst interpretation: at the FY2026 reference price, lower EPS meant P/E did not de-rate, while a larger book base reduced P/B. P/E and P/B must be read with ROE and capital allocation.")
    page()

    d.add_heading("8. Listing and Subsequent Share Performance", level=1)
    para("HMIL opened at ₹1,934 on NSE and closed at ₹1,819.60, down 7.16%. BSE closed at ₹1,820.40, down 7.12%. Contemporaneous reports cited valuation concerns and sector slowing; these are market commentary, not audited facts. [8][9]")
    table([["Reference", "Date", "Close ₹", "Return vs issue"], ["Issue", "17 Oct 2024", "1,960.00", "0.00%"], ["NSE listing", "22 Oct 2024", "1,819.60", "−7.16%"], ["30-day", "30th calendar day", "1,829.80", "−6.64%"], ["90-day", "90th calendar day", "1,789.10", "−8.72%"], ["FY25 close", "31 Mar 2025", "1,707.65", "−12.87%"], ["FY26 close", "30 Mar 2026", "1,778.00", "−9.29%"]])
    d.add_picture(str(charts["price_journey"]), width=Cm(16.8))
    para("The FY2026 close was 2.29% below the NSE listing close. J.P. Morgan reports QIB holdings rose from 13.14% at issue to 15.12% at FY2026 and that the shares were frequently traded. [6]")
    para("Data-date disclosure: the last observation is 30 March 2026 at ₹1,778.00. An intraday 7 December 2026 snapshot was not treated as an official close and is excluded.")
    page()

    d.add_heading("9. SWOT Analysis", level=1)
    table([
        ["Strengths", "Weaknesses"],
        ["Scale, 13-model portfolio, brand and service network; exports and localisation; low debt and cash buffer; SUV-led mix; group technology.", "Domestic decline in FY2026; Creta/SUV concentration; related-party dependency; slower product enhancement; low EV share; new-plant fixed costs."],
        ["Opportunities", "Threats"],
        ["Market growth and low penetration; capacity expansion; export demand; premiumisation; localised EVs/hybrids; policy support.", "Intense competition; discounts and input inflation; geopolitical/export risk; rapid EV transition; regulation; valuation compression."],
    ])
    para("Analyst interpretation: HMIL is a strong business facing an execution test. New capacity and technology must convert into profitable volume growth without discount-led competition. Exports hedge domestic weakness but add currency and geopolitical exposure.")
    page()

    d.add_heading("10. Risk Assessment", level=1)
    table([
        ["Risk", "Evidence / transmission", "Assessment"], ["Competition/product cycle", "Domestic units fell 2.3% while industry grew 7.9%.", "High"],
        ["Product/SUV concentration", "SUVs were 68.3% of FY2026 domestic units.", "High"], ["Group dependency", "Royalty, technology, exports and related-party sourcing.", "High structural"],
        ["Supplier concentration", "Top five supplied 43.73% of FY2024 parts/materials purchase cost.", "Medium–high"],
        ["Export/geopolitical", "Exports were 24.53% of FY2026 units; freight, currency and market access risks.", "Medium–high"],
        ["Capex/utilisation", "Pune fixed costs rose during stabilisation.", "Medium"], ["Regulation/technology", "Safety, emissions, EV and localisation rules require investment.", "Medium–high"],
        ["Financial reporting", "Audit-trail exceptions despite adequate/effective controls opinion.", "Monitor"], ["Valuation", "High issue multiple increases sensitivity to earnings downgrades.", "High at issue"],
    ])
    para("The risks are correlated: slower product cycles reduce utilisation and pricing power; costs compress margins; lower ROE can compress valuation. Mitigation should be judged by evidence—share, margin, utilisation, EV launches and audit-trail remediation—not by policy statements alone.")
    page()

    d.add_heading("11. Findings, Conclusion and Student Learning", level=1)
    bullets([
        "The offer was a 100% OFS; HMIL received no fresh capital.",
        "Final size was ₹27,858.747 crore; issue P/E was 26.28x and P/B 14.93x.",
        "NSE closed 7.16% below issue on listing; later dated closes also remained below issue.",
        "FY2026 revenue grew 2.27%, but PAT fell 3.70% and net margin declined to 7.68%.",
        "Exports grew 16.4% while domestic volumes fell 2.3%.",
        "FY2026 equity reached ₹20,015.02 crore and borrowings were below ₹1,000 crore.",
        "Product renewal, utilisation, cost control and EV transition are now the key execution variables.",
    ])
    para("Conclusion: HMIL’s IPO was a landmark listing that created public ownership and liquidity, but it did not inject capital into the operating company. The issue price assumed sustained high margins and productive growth. FY2025–FY2026 evidence shows a harder environment with flat revenue, lower profit and domestic share pressure, despite a strong balance sheet. The correct conclusion is balanced: real business strengths and a successful market-access event, but limited valuation cushion and a significant execution test. No buy/sell recommendation follows.")
    para("Student learning: distinguish fresh issue from OFS; read offer documents; build financial analysis from audited statements; calculate consistent ratios; separate fundamentals from sentiment; disclose dates and limitations.")
    page()

    d.add_heading("References and Source Register", level=1)
    para("All URLs accessed 9 December 2026. Official issuer, SEBI and exchange sources are prioritised.")
    for n, title, url in REFERENCES:
        p = d.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        r = p.add_run(f"[{n}] {title}\n")
        r.font.size = Pt(8.5)
        r2 = p.add_run(url)
        r2.font.size = Pt(8)
        r2.font.color.rgb = RGBColor.from_string("007C83")

    d.core_properties.title = "IPO Analysis and Company Evaluation — Hyundai Motor India Limited"
    d.core_properties.subject = "Academic IPO analysis"
    d.core_properties.author = "Jeevan Bagade"
    d.save(path)
    return path


def main() -> None:
    write_csv_data()
    charts = make_charts()
    pdf = build_pdf(charts)
    docx = build_docx(charts)
    print(f"PDF: {pdf}")
    print(f"DOCX: {docx}")


if __name__ == "__main__":
    main()
