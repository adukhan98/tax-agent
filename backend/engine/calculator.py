from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

import yaml

MONEY = Decimal("0.01")


def _d(value: Any) -> Decimal:
    if value is None:
        return Decimal("0")
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        raise TypeError("Boolean values are not valid monetary inputs")
    return Decimal(str(value))


def _money(value: Decimal) -> Decimal:
    return value.quantize(MONEY, rounding=ROUND_HALF_UP)


def _to_float(value: Decimal) -> float:
    return float(_money(value))


def load_rules(
    federal_rules_path: str | Path | None = None,
    ontario_rules_path: str | Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    base_path = Path(__file__).resolve().parent.parent / "tax_rules"
    federal_path = Path(federal_rules_path) if federal_rules_path else base_path / "2025_federal.yaml"
    ontario_path = Path(ontario_rules_path) if ontario_rules_path else base_path / "2025_ontario.yaml"

    with federal_path.open("r", encoding="utf-8") as file:
        federal_rules = yaml.safe_load(file)

    with ontario_path.open("r", encoding="utf-8") as file:
        ontario_rules = yaml.safe_load(file)

    return federal_rules, ontario_rules


def _progressive_tax(income: Decimal, brackets: list[dict[str, Any]]) -> Decimal:
    taxable_income = max(income, Decimal("0"))
    if taxable_income == 0:
        return Decimal("0")

    tax = Decimal("0")
    lower = Decimal("0")

    for bracket in brackets:
        rate = _d(bracket["rate"])
        upper_raw = bracket.get("upto")
        if upper_raw is None:
            tax += (taxable_income - lower) * rate
            break

        upper = _d(upper_raw)
        portion = min(taxable_income, upper) - lower
        if portion > 0:
            tax += portion * rate

        if taxable_income <= upper:
            break

        lower = upper

    return tax


def _extract_amount_from_boxes(data: dict[str, Any], preferred_boxes: list[str]) -> Decimal:
    boxes = data.get("boxes")
    if not isinstance(boxes, list):
        return Decimal("0")

    normalized = {str(box).lstrip("0") for box in preferred_boxes}
    for item in boxes:
        if not isinstance(item, dict):
            continue
        box_number = str(item.get("boxNumber", "")).lstrip("0")
        if box_number in normalized:
            return _d(item.get("amount", 0))

    return Decimal("0")


def _extract_amount(data: dict[str, Any], keys: list[str], preferred_boxes: list[str] | None = None) -> Decimal:
    for key in keys:
        if key in data:
            return _d(data[key])

    if preferred_boxes:
        return _extract_amount_from_boxes(data, preferred_boxes)

    return Decimal("0")


def _compute_self_employment(source_data: dict[str, Any], federal_rules: dict[str, Any]) -> dict[str, Any]:
    self_emp_rules = federal_rules["self_employment"]
    expense_rules = self_emp_rules.get("expense_rules", {})
    default_fraction = _d(self_emp_rules.get("default_deductible_fraction", 1))
    eligible_categories = set(self_emp_rules.get("eligible_expense_categories", []))

    revenue = _extract_amount(source_data, ["revenue", "grossIncome", "amount"])
    expenses = source_data.get("expenses", {})

    total_deductible_expenses = Decimal("0")
    deductible_expense_breakdown: dict[str, float] = {}

    if isinstance(expenses, dict):
        for category, raw_amount in expenses.items():
            if category not in eligible_categories:
                continue

            amount = _d(raw_amount)
            category_fraction = _d(expense_rules.get(category, {}).get("deductible_fraction", default_fraction))
            deductible_amount = max(amount, Decimal("0")) * category_fraction

            total_deductible_expenses += deductible_amount
            deductible_expense_breakdown[category] = _to_float(deductible_amount)

    net_income = max(revenue - total_deductible_expenses, Decimal("0"))

    return {
        "revenue": revenue,
        "deductible_expenses": total_deductible_expenses,
        "net_income": net_income,
        "deductible_expense_breakdown": deductible_expense_breakdown,
    }


def _compute_t4a_income(source_data: dict[str, Any]) -> dict[str, Decimal]:
    pension_income = _extract_amount(
        source_data,
        ["pensionIncome", "line11500"],
        preferred_boxes=["16"],
    )
    commission_income = _extract_amount(
        source_data,
        ["commissionIncome", "commissions", "line10400"],
        preferred_boxes=["20"],
    )
    scholarship_income = _extract_amount(
        source_data,
        ["scholarshipIncome", "scholarships", "line13010"],
        preferred_boxes=["105"],
    )
    other_income = _extract_amount(
        source_data,
        ["otherIncome", "line13000"],
        preferred_boxes=["48"],
    )

    categorized_total = pension_income + commission_income + scholarship_income + other_income
    if categorized_total > 0:
        total_income = categorized_total
    else:
        # Fallback for generic parsers that provide a single amount without typed boxes.
        total_income = _extract_amount(source_data, ["amount", "income", "line13000", "line11500", "line10400"])

    return {
        "pension_income": pension_income,
        "commission_income": commission_income,
        "scholarship_income": scholarship_income,
        "other_income": other_income,
        "total_income": total_income,
    }


def _compute_rrsp_deduction(requested: Decimal, earned_income: Decimal, deduction_details: dict[str, Any], federal_rules: dict[str, Any]) -> Decimal:
    rrsp_rules = federal_rules["rrsp"]
    annual_limit = _d(rrsp_rules["annual_limit"])
    income_limit = max(earned_income, Decimal("0")) * _d(rrsp_rules["max_deduction_percent_of_earned_income"])
    cap = min(annual_limit, income_limit)

    contribution_room = deduction_details.get("contributionRoom")
    if contribution_room is not None:
        cap = min(cap, _d(contribution_room))

    return max(min(requested, cap), Decimal("0"))


def _compute_home_office_deduction(deduction: dict[str, Any], federal_rules: dict[str, Any]) -> Decimal:
    details = deduction.get("details")
    if not isinstance(details, dict):
        return max(_d(deduction.get("amount", 0)), Decimal("0"))

    method = details.get("method")
    home_office_rules = federal_rules["home_office"]

    if method == "simplified":
        days_worked = max(_d(details.get("daysWorkedFromHome", 0)), Decimal("0"))
        per_day_rate = _d(home_office_rules["simplified"]["per_day_rate"])
        max_amount = _d(home_office_rules["simplified"]["max_amount"])
        return min(days_worked * per_day_rate, max_amount)

    if method == "detailed":
        expenses = details.get("expenses", {})
        if not isinstance(expenses, dict):
            return Decimal("0")

        allowed = set(home_office_rules["detailed"].get("allowed_categories", []))
        workspace_use_percent = _d(details.get("workspaceUsePercent", 100))
        usage_multiplier = max(workspace_use_percent, Decimal("0")) / Decimal("100")

        eligible_total = sum(
            (_d(amount) for category, amount in expenses.items() if category in allowed),
            start=Decimal("0"),
        )

        return max(eligible_total * usage_multiplier, Decimal("0"))

    return max(_d(deduction.get("amount", 0)), Decimal("0"))


def _compute_self_employed_cpp(self_employment_income: Decimal, federal_rules: dict[str, Any]) -> Decimal:
    cpp_rules = federal_rules["cpp"]
    pensionable_income = min(
        max(self_employment_income - _d(cpp_rules["base_exemption"]), Decimal("0")),
        _d(cpp_rules["max_self_employed_contribution"]) / _d(cpp_rules["self_employed_rate"]),
    )

    contribution = pensionable_income * _d(cpp_rules["self_employed_rate"])
    return min(contribution, _d(cpp_rules["max_self_employed_contribution"]))


def _compute_self_employed_cpp2(self_employment_income: Decimal, federal_rules: dict[str, Any]) -> Decimal:
    cpp2_rules = federal_rules.get("cpp2")
    if not isinstance(cpp2_rules, dict):
        return Decimal("0")

    lower_bound = _d(cpp2_rules["lower_bound"])
    upper_bound = _d(cpp2_rules["upper_bound"])
    max_pensionable = max(upper_bound - lower_bound, Decimal("0"))
    pensionable_income = min(max(self_employment_income - lower_bound, Decimal("0")), max_pensionable)

    contribution = pensionable_income * _d(cpp2_rules["self_employed_rate"])
    return min(contribution, _d(cpp2_rules["max_self_employed_contribution"]))


def _compute_ontario_surtax(ontario_tax_after_credits: Decimal, ontario_rules: dict[str, Any]) -> Decimal:
    surtax_rules = ontario_rules["surtax"]
    first_threshold = _d(surtax_rules["first_threshold"])
    second_threshold = _d(surtax_rules["second_threshold"])
    first_rate = _d(surtax_rules["first_rate"])
    second_rate = _d(surtax_rules["second_rate"])

    first_component = max(ontario_tax_after_credits - first_threshold, Decimal("0")) * first_rate
    second_component = max(ontario_tax_after_credits - second_threshold, Decimal("0")) * second_rate

    return first_component + second_component


def _compute_ontario_health_premium(taxable_income: Decimal, ontario_rules: dict[str, Any]) -> Decimal:
    for bracket in ontario_rules["health_premium"]["brackets"]:
        upper = bracket.get("upto")
        if upper is not None and taxable_income > _d(upper):
            continue

        if "flat" in bracket:
            return _d(bracket["flat"])

        premium = _d(bracket.get("base", 0)) + (taxable_income - _d(bracket["over"])) * _d(bracket["rate"])
        cap = bracket.get("max_for_bracket")
        if cap is not None:
            premium = min(premium, _d(cap))

        return max(premium, Decimal("0"))

    return Decimal("0")


def calculate_tax(
    payload: dict[str, Any],
    federal_rules_path: str | Path | None = None,
    ontario_rules_path: str | Path | None = None,
) -> dict[str, Any]:
    federal_root, ontario_root = load_rules(federal_rules_path, ontario_rules_path)
    ontario_rules = ontario_root["ontario"]

    income_sources = payload.get("income_sources", [])
    deductions = payload.get("deductions", [])

    employment_income = Decimal("0")
    investment_income = Decimal("0")
    t4a_pension_income = Decimal("0")
    t4a_commission_income = Decimal("0")
    t4a_scholarship_income = Decimal("0")
    t4a_other_income = Decimal("0")
    t4a_total_income = Decimal("0")
    self_employment_net_income = Decimal("0")

    employee_cpp = Decimal("0")
    employee_ei = Decimal("0")
    tax_withheld = _d(payload.get("tax_withheld", 0))

    self_employment_expense_breakdown: dict[str, float] = {}

    if isinstance(income_sources, list):
        for source in income_sources:
            if not isinstance(source, dict):
                continue

            source_type = source.get("type")
            source_data = source.get("data", {})
            if not isinstance(source_data, dict):
                source_data = {}

            if source_type == "T4":
                employment_income += _extract_amount(
                    source_data,
                    ["employmentIncome", "amount", "line10100"],
                    preferred_boxes=["14"],
                )
                employee_cpp += _extract_amount(
                    source_data,
                    ["cppContributions", "cpp", "employeeCpp"],
                    preferred_boxes=["16"],
                )
                employee_cpp += _extract_amount(
                    source_data,
                    ["cpp2Contributions", "cpp2", "employeeCpp2"],
                    preferred_boxes=["16A", "17A"],
                )
                employee_ei += _extract_amount(
                    source_data,
                    ["eiPremiums", "ei", "employeeEi"],
                    preferred_boxes=["18"],
                )
                tax_withheld += _extract_amount(
                    source_data,
                    ["incomeTaxDeducted", "taxWithheld"],
                    preferred_boxes=["22"],
                )
            elif source_type == "T4A":
                t4a_income = _compute_t4a_income(source_data)
                t4a_pension_income += t4a_income["pension_income"]
                t4a_commission_income += t4a_income["commission_income"]
                t4a_scholarship_income += t4a_income["scholarship_income"]
                t4a_other_income += t4a_income["other_income"]
                t4a_total_income += t4a_income["total_income"]
            elif source_type in {"T5", "T3"}:
                investment_income += _extract_amount(
                    source_data,
                    ["amount", "income", "line12100", "line13000"],
                )
            elif source_type == "selfEmployment":
                self_emp = _compute_self_employment(source_data, federal_root)
                self_employment_net_income += self_emp["net_income"]
                for category, amount in self_emp["deductible_expense_breakdown"].items():
                    self_employment_expense_breakdown[category] = (
                        self_employment_expense_breakdown.get(category, 0.0) + amount
                    )

    total_income = employment_income + investment_income + t4a_total_income + self_employment_net_income

    rrsp_deduction = Decimal("0")
    home_office_deduction = Decimal("0")
    other_deductions = Decimal("0")

    if isinstance(deductions, list):
        for deduction in deductions:
            if not isinstance(deduction, dict):
                continue

            deduction_type = deduction.get("type")
            amount = max(_d(deduction.get("amount", 0)), Decimal("0"))
            details = deduction.get("details", {})
            if not isinstance(details, dict):
                details = {}

            if deduction_type == "rrsp":
                rrsp_deduction += _compute_rrsp_deduction(amount, total_income, details, federal_root)
            elif deduction_type == "homeOffice":
                home_office_deduction += _compute_home_office_deduction(deduction, federal_root)
            else:
                other_deductions += amount

    self_employed_cpp_base = _compute_self_employed_cpp(self_employment_net_income, federal_root)
    self_employed_cpp2 = _compute_self_employed_cpp2(self_employment_net_income, federal_root)
    self_employed_cpp = self_employed_cpp_base + self_employed_cpp2
    self_employed_cpp_deduction = self_employed_cpp / Decimal("2")

    total_deductions = rrsp_deduction + home_office_deduction + other_deductions + self_employed_cpp_deduction
    taxable_income = max(total_income - total_deductions, Decimal("0"))

    federal_tax_before_credits = _progressive_tax(taxable_income, federal_root["federal"]["brackets"])
    ontario_tax_before_credits = _progressive_tax(taxable_income, ontario_rules["brackets"])

    federal_credit_rate = _d(federal_root["federal"]["credit_rate"])
    ontario_credit_rate = _d(ontario_rules["credit_rate"])

    federal_credits = Decimal("0")
    ontario_credits = Decimal("0")

    if federal_root["non_refundable_credits"].get("basic_personal", True):
        federal_credits += _d(federal_root["federal"]["basic_personal_amount"]) * federal_credit_rate
    if federal_root["non_refundable_credits"].get("cpp_contributions", True):
        federal_credits += (employee_cpp + self_employed_cpp / Decimal("2")) * federal_credit_rate
    if federal_root["non_refundable_credits"].get("ei_premiums", True):
        federal_credits += employee_ei * federal_credit_rate

    if ontario_root["credits"].get("basic_personal", True):
        ontario_credits += _d(ontario_rules["basic_personal_amount"]) * ontario_credit_rate
    if ontario_root["credits"].get("cpp_contributions", True):
        ontario_credits += (employee_cpp + self_employed_cpp / Decimal("2")) * ontario_credit_rate
    if ontario_root["credits"].get("ei_premiums", True):
        ontario_credits += employee_ei * ontario_credit_rate

    federal_tax_after_credits = max(federal_tax_before_credits - federal_credits, Decimal("0"))
    ontario_tax_after_credits = max(ontario_tax_before_credits - ontario_credits, Decimal("0"))

    ontario_surtax = _compute_ontario_surtax(ontario_tax_after_credits, ontario_rules)
    ontario_health_premium = _compute_ontario_health_premium(taxable_income, ontario_rules)

    total_payable = federal_tax_after_credits + ontario_tax_after_credits + ontario_surtax + ontario_health_premium
    refund_or_owing = tax_withheld - total_payable

    if refund_or_owing > 0:
        balance_status = "refund"
    elif refund_or_owing < 0:
        balance_status = "owing"
    else:
        balance_status = "settled"

    result = {
        "total_income": _to_float(total_income),
        "total_deductions": _to_float(total_deductions),
        "taxable_income": _to_float(taxable_income),
        "federal_tax": _to_float(federal_tax_after_credits),
        "provincial_tax": _to_float(ontario_tax_after_credits + ontario_surtax + ontario_health_premium),
        "refund_or_owing": _to_float(refund_or_owing),
        "breakdown": {
            "employment_income": _to_float(employment_income),
            "investment_income": _to_float(investment_income),
            "t4a_pension_income": _to_float(t4a_pension_income),
            "t4a_commission_income": _to_float(t4a_commission_income),
            "t4a_scholarship_income": _to_float(t4a_scholarship_income),
            "t4a_other_income": _to_float(t4a_other_income),
            "t4a_total_income": _to_float(t4a_total_income),
            "self_employment_net_income": _to_float(self_employment_net_income),
            "self_employment_expense_breakdown": self_employment_expense_breakdown,
            "rrsp_deduction": _to_float(rrsp_deduction),
            "home_office_deduction": _to_float(home_office_deduction),
            "other_deductions": _to_float(other_deductions),
            "self_employed_cpp": _to_float(self_employed_cpp),
            "self_employed_cpp_base": _to_float(self_employed_cpp_base),
            "self_employed_cpp2": _to_float(self_employed_cpp2),
            "self_employed_cpp_deduction": _to_float(self_employed_cpp_deduction),
            "employee_cpp": _to_float(employee_cpp),
            "employee_ei": _to_float(employee_ei),
            "federal_tax_before_credits": _to_float(federal_tax_before_credits),
            "federal_credits": _to_float(federal_credits),
            "federal_tax_after_credits": _to_float(federal_tax_after_credits),
            "ontario_tax_before_credits": _to_float(ontario_tax_before_credits),
            "ontario_credits": _to_float(ontario_credits),
            "ontario_tax_after_credits": _to_float(ontario_tax_after_credits),
            "ontario_surtax": _to_float(ontario_surtax),
            "ontario_health_premium": _to_float(ontario_health_premium),
            "tax_withheld": _to_float(tax_withheld),
            "total_payable": _to_float(total_payable),
            "balance_status": balance_status,
        },
    }

    return result
