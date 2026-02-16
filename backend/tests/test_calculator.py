import unittest

from engine.calculator import calculate_tax


class CalculatorTests(unittest.TestCase):
    def assert_money(self, actual: float, expected: float, places: int = 2) -> None:
        self.assertAlmostEqual(actual, expected, places=places)

    def test_employment_only_t4_case(self) -> None:
        payload = {
            "income_sources": [
                {
                    "type": "T4",
                    "data": {
                        "employmentIncome": 80000,
                        "cppContributions": 3500,
                        "eiPremiums": 1000,
                        "incomeTaxDeducted": 15000,
                    },
                }
            ],
            "deductions": [],
        }

        result = calculate_tax(payload)

        self.assert_money(result["total_income"], 80000.0)
        self.assert_money(result["total_deductions"], 0.0)
        self.assert_money(result["taxable_income"], 80000.0)
        self.assert_money(result["federal_tax"], 10150.03)
        self.assert_money(result["provincial_tax"], 5048.27)
        self.assert_money(result["refund_or_owing"], -198.30)
        self.assertEqual(result["breakdown"]["balance_status"], "owing")

    def test_self_employment_rrsp_and_home_office_simplified(self) -> None:
        payload = {
            "income_sources": [
                {
                    "type": "T4",
                    "data": {
                        "employmentIncome": 40000,
                        "cppContributions": 2000,
                        "eiPremiums": 700,
                        "incomeTaxDeducted": 5000,
                    },
                },
                {
                    "type": "selfEmployment",
                    "data": {
                        "revenue": 30000,
                        "expenses": {
                            "supplies": 5000,
                            "meals_entertainment": 2000,
                            "software": 1000,
                        },
                    },
                },
            ],
            "deductions": [
                {"type": "rrsp", "amount": 6000, "details": {"contributionRoom": 10000}},
                {
                    "type": "homeOffice",
                    "amount": 0,
                    "details": {"method": "simplified", "daysWorkedFromHome": 220},
                },
            ],
        }

        result = calculate_tax(payload)

        self.assert_money(result["total_income"], 63000.0)
        self.assert_money(result["breakdown"]["self_employment_net_income"], 23000.0)
        self.assert_money(result["breakdown"]["self_employed_cpp"], 2320.50)
        self.assert_money(result["breakdown"]["home_office_deduction"], 440.0)
        self.assert_money(result["breakdown"]["rrsp_deduction"], 6000.0)
        self.assert_money(result["taxable_income"], 55399.75)

    def test_rrsp_capped_by_contribution_room(self) -> None:
        payload = {
            "income_sources": [
                {
                    "type": "T4",
                    "data": {
                        "employmentIncome": 120000,
                        "cppContributions": 3900,
                        "eiPremiums": 1050,
                        "incomeTaxDeducted": 26000,
                    },
                }
            ],
            "deductions": [
                {
                    "type": "rrsp",
                    "amount": 30000,
                    "details": {"contributionRoom": 10000},
                }
            ],
        }

        result = calculate_tax(payload)

        self.assert_money(result["breakdown"]["rrsp_deduction"], 10000.0)
        self.assert_money(result["taxable_income"], 110000.0)

    def test_t4a_is_not_lumped_into_investment_income(self) -> None:
        payload = {
            "income_sources": [
                {
                    "type": "T4A",
                    "data": {
                        "pensionIncome": 5000,
                        "commissionIncome": 1200,
                        "scholarshipIncome": 800,
                    },
                }
            ],
            "deductions": [],
        }

        result = calculate_tax(payload)

        self.assert_money(result["breakdown"]["t4a_total_income"], 7000.0)
        self.assert_money(result["breakdown"]["investment_income"], 0.0)
        self.assert_money(result["total_income"], 7000.0)

    def test_self_employed_cpp2_is_applied_above_first_ceiling(self) -> None:
        payload = {
            "income_sources": [
                {
                    "type": "selfEmployment",
                    "data": {
                        "revenue": 100000,
                        "expenses": {},
                    },
                }
            ],
            "deductions": [],
        }

        result = calculate_tax(payload)

        self.assert_money(result["breakdown"]["self_employed_cpp_base"], 8068.0)
        self.assert_money(result["breakdown"]["self_employed_cpp2"], 792.0)
        self.assert_money(result["breakdown"]["self_employed_cpp"], 8860.0)
        self.assert_money(result["breakdown"]["self_employed_cpp_deduction"], 4430.0)

    def test_high_income_applies_ontario_surtax_and_max_health_premium(self) -> None:
        payload = {
            "income_sources": [
                {
                    "type": "T4",
                    "data": {
                        "employmentIncome": 240000,
                        "cppContributions": 4034,
                        "eiPremiums": 1077,
                        "incomeTaxDeducted": 70000,
                    },
                }
            ],
            "deductions": [],
        }

        result = calculate_tax(payload)

        self.assert_money(result["taxable_income"], 240000.0)
        self.assert_money(result["breakdown"]["ontario_health_premium"], 900.0)
        self.assertGreater(result["breakdown"]["ontario_surtax"], 0.0)


if __name__ == "__main__":
    unittest.main()
