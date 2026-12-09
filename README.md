# Hyundai Motor India Limited — IPO Analysis and Company Evaluation

**Academic report | Indian financial markets**

This repository contains the research notes, calculation workbook, reproducible figures and the final PDF-ready report for a study of Hyundai Motor India Limited’s October 2024 IPO.

## Deliverables

- `output/Hyundai_Motor_India_IPO_Analysis.pdf` — final typeset report (ReportLab, 18 A4 pages).
- `output/Hyundai_Motor_India_IPO_Analysis.docx` — editable companion manuscript.
- `sources/source_notes.md` — dated source register, extracted figures and data-quality decisions.
- `data/financial_data.csv` and `data/valuation_data.csv` — audited inputs and calculated outputs.
- `figures/` — report charts.
- `scripts/build_report.py` — calculation, chart and document generator.

## Reproduce

```bash
python -m venv .venv
.venv/bin/pip install reportlab matplotlib python-docx pypdf pandas numpy
.venv/bin/python scripts/build_report.py
```

## Scope and limitations

The financial analysis uses audited **consolidated Ind AS** statements for FY2024–FY2026. FY2024 is the last audited year available at the IPO. Post-listing price observations end on **30 March 2026** (the last trading day before the 31 March market holiday); they are not live prices. Figures are rounded, totals may not add due to rounding, and calculated ratios are explicitly identified as analyst calculations. This is an academic study, not investment advice or a recommendation.
