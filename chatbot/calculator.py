"""
calculator.py - financial calculations and number parsing.

Rule 5:  Remaining Balance = Total Income - Total Expenses

This file contains NO chatbot logic. It only:
  1. finds numbers in text and validates them,
  2. does the math (using Decimal, so 0.1 + 0.2 is exactly 0.3),
  3. builds a readable report.
"""
import re
from decimal import Decimal, InvalidOperation

MAX_AMOUNT = Decimal("1000000000000")  # 1 trillion: anything bigger is treated as a typo


class CalculationError(ValueError):
    """Raised when a number typed by the user is invalid. The message is shown to the user."""


# A number such as 1000, 1,000, 1,000.50 or -50.  Order matters: the comma form is tried first.
_NUM = r"(-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?)"

# Words that introduce an income amount / an expense amount.
# "\D{0,30}?" allows up to 30 non-digit characters between the word and the number,
# so "income is 1000", "income of $1,000" and "I earn 1000" all work.
_INCOME_RE = re.compile(
    r"\b(?:income|salary|earn|earns|earned|earning|earnings|revenue|wage|wages)\b\D{0,30}?" + _NUM,
    re.IGNORECASE,
)
_EXPENSE_RE = re.compile(
    r"\b(?:expense|expenses|spend|spends|spent|spending|cost|costs|bill|bills)\b\D{0,30}?" + _NUM,
    re.IGNORECASE,
)
_ANY_NUMBER_RE = re.compile(_NUM)
# "5k", "2 million" ... are rejected on purpose: silently reading "5k" as 5 would be wrong.
_SUFFIX_RE = re.compile(r"\s?(?:k|m|b|thousand|million|billion)\b", re.IGNORECASE)


def _to_decimal(number_text, text_after=""):
    """Convert matched text to a validated, non-negative Decimal."""
    if _SUFFIX_RE.match(text_after):
        raise CalculationError(
            "Please write the full number without letters like k or million (for example 5000)."
        )
    try:
        value = Decimal(number_text.replace(",", ""))
    except InvalidOperation:
        raise CalculationError("I couldn't read that number. Please type it like 1000 or 1,250.50.")
    if value < 0:
        raise CalculationError("Amounts can't be negative. Please enter a positive number.")
    if value > MAX_AMOUNT:
        raise CalculationError("That number is too large. Please check it and try again.")
    return value


def extract_income_expenses(text):
    """Find income and expenses in a sentence. Returns (income, expenses); a missing one is None."""
    values = []
    for pattern in (_INCOME_RE, _EXPENSE_RE):
        match = pattern.search(text)
        values.append(_to_decimal(match.group(1), text[match.end():]) if match else None)
    return tuple(values)


def parse_amount(text):
    """Read ONE amount from a reply such as '1000' or '$1,250.50'.
    Returns None if there is no number; raises CalculationError if invalid."""
    matches = list(_ANY_NUMBER_RE.finditer(text))
    if not matches:
        return None
    if len(matches) > 1:
        raise CalculationError("I found more than one number. Please send just one amount.")
    match = matches[0]
    return _to_decimal(match.group(1), text[match.end():])


def calculate_balance(income, expenses):
    """Return a dict with the remaining balance and the saving/spending percentages."""
    income, expenses = Decimal(income), Decimal(expenses)
    balance = income - expenses
    if income > 0:
        savings_rate = (balance / income * 100).quantize(Decimal("0.1"))
        spending_rate = (expenses / income * 100).quantize(Decimal("0.1"))
    else:  # avoid dividing by zero
        savings_rate = spending_rate = None
    return {
        "income": income,
        "expenses": expenses,
        "balance": balance,
        "savings_rate": savings_rate,
        "spending_rate": spending_rate,
    }


def money(value):
    """1234.5 -> '1,234.50'"""
    return f"{Decimal(value):,.2f}"


def format_balance_report(result):
    """Turn calculate_balance() output into a chat message, with simple rule-based feedback."""
    balance, rate = result["balance"], result["savings_rate"]
    lines = [
        "🧮 **Your balance summary**",
        f"• Total income: {money(result['income'])}",
        f"• Total expenses: {money(result['expenses'])}",
        f"• **Remaining balance: {money(balance)}**",
        "",
        "Formula: Remaining Balance = Total Income - Total Expenses",
        "",
    ]
    # Feedback rules (IF / ELSE):
    if balance < 0:
        lines.append(
            f"⚠️ You are spending **{money(-balance)} more than you earn**. "
            "Review your expenses (start with the discretionary ones) or look for extra income."
        )
    elif balance == 0:
        lines.append("⚖️ You are breaking even: nothing is left for savings. Try to free up a small amount each month.")
    else:
        if rate is not None:
            lines.append(f"You spend {result['spending_rate']}% of your income and keep {rate}%.")
        if rate is not None and rate >= 20:
            lines.append("✅ Great! You are at or above the common 20% savings target.")
        else:
            lines.append("💡 A common goal is to save at least 20% of your income. Small steps count.")
    return "\n".join(lines)
