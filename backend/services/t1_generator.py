from __future__ import annotations

from datetime import datetime
from typing import Any

from fpdf import FPDF


def _value(data: dict[str, Any], *keys: str) -> float:
    current: Any = data
    for key in keys:
        if not isinstance(current, dict):
            return 0.0
        current = current.get(key)

    if isinstance(current, (int, float)):
        return float(current)
    return 0.0


def generate_t1_pdf(calculation: dict[str, Any], return_id: str | None = None) -> bytes:
    breakdown = calculation.get("breakdown", {}) if isinstance(calculation, dict) else {}

    line_10100 = _value(breakdown, "employment_income")
    line_12100 = _value(breakdown, "investment_income")
    line_13000 = _value(breakdown, "t4a_total_income")
    line_13500 = _value(breakdown, "self_employment_net_income")
    line_20800 = _value(breakdown, "rrsp_deduction")
    line_22900 = _value(breakdown, "other_deductions") + _value(breakdown, "home_office_deduction")
    line_43500 = _value(breakdown, "total_payable")
    line_48200 = _value(breakdown, "tax_withheld")

    refund_or_owing = _value(calculation, "refund_or_owing")
    line_48400 = refund_or_owing if refund_or_owing > 0 else 0.0
    line_48500 = abs(refund_or_owing) if refund_or_owing < 0 else 0.0

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, "T1 General (Draft Output)", ln=1)

    pdf.set_font("Helvetica", "", 10)
    generated_at = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    pdf.cell(0, 7, f"Generated: {generated_at}", ln=1)
    if return_id:
        pdf.cell(0, 7, f"Return ID: {return_id}", ln=1)

    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, "Key T1 Line Mapping", ln=1)

    pdf.set_font("Helvetica", "", 10)
    lines = [
        ("Line 10100 - Employment income", line_10100),
        ("Line 12100 - Investment income", line_12100),
        ("Line 13000 - Other income (incl. T4A)", line_13000),
        ("Line 13500 - Self-employment income", line_13500),
        ("Line 20800 - RRSP deduction", line_20800),
        ("Line 22900 - Other deductions", line_22900),
        ("Line 43500 - Total payable", line_43500),
        ("Line 48200 - Total tax deducted", line_48200),
        ("Line 48400 - Refund", line_48400),
        ("Line 48500 - Balance owing", line_48500),
    ]

    for label, amount in lines:
        pdf.cell(140, 7, label)
        pdf.cell(0, 7, f"${amount:,.2f}", ln=1)

    pdf.ln(4)
    pdf.multi_cell(
        0,
        6,
        "This PDF is an interim generated draft. Later steps will produce CRA-compatible schedules "
        "(Schedule 1, ON428, T2125) and finalized T1 formatting.",
    )

    raw_pdf = pdf.output(dest="S")
    if isinstance(raw_pdf, bytes):
        return raw_pdf
    if isinstance(raw_pdf, bytearray):
        return bytes(raw_pdf)
    return raw_pdf.encode("latin-1")
