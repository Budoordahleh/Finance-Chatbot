"""
engine.py - the rule-based engine (no UI code here).

How it works, step by step
--------------------------
1. Rules live in rules/rules.json (id, keywords, response, quick replies).
2. A user message is normalised (lower-case, punctuation removed).
3. Every rule is scored: each keyword found in the message adds its length to the score.
4. The rule with the highest score wins (ties: the rule listed first in the file wins).
5. No rule matches -> the "unknown question" rule: ask to rephrase / pick a topic.

Special cases handled before step 3-5:
   * the user gives income AND expenses in one sentence -> calculate the balance (Rule 5)
   * a step-by-step calculation is in progress ("state") -> read the next number

The engine is STATELESS: any conversation state is passed in and returned
(a small dict), so the web server can run several workers safely.
"""
import json
import logging
import re
from pathlib import Path

from .calculator import (
    CalculationError,
    calculate_balance,
    extract_income_expenses,
    format_balance_report,
    money,
    parse_amount,
)

log = logging.getLogger(__name__)

DEFAULT_RULES_PATH = Path(__file__).resolve().parent.parent / "rules" / "rules.json"
MAX_MESSAGE_LENGTH = 500
CANCEL_WORDS = {"cancel", "stop", "quit", "exit", "never mind", "nevermind", "no"}


class RulesError(Exception):
    """Raised when rules.json is missing or badly formed (with a helpful message)."""


def normalize(text):
    """'What is INCOME?!' -> 'what is income'"""
    text = re.sub(r"[^\w\s]|_", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


class Rule:
    """One rule loaded from rules.json."""

    def __init__(self, data):
        self.id = data["id"]
        self.title = data.get("title", self.id)
        self.type = data.get("type", "answer")      # answer | calculator | reset
        self.max_words = data.get("max_words")       # optional: only match short messages
        # True for income/expenses: "my income is 2000" starts the balance calculator
        # instead of just explaining what income is.
        self.amount_aware = data.get("amount_aware", False)
        self.response = data["response"]
        self.quick_replies = data.get("quick_replies", [])
        self.keywords = [normalize(k) for k in data["keywords"]]
        # Whole-word match; an optional plural ending ("budget" also matches "budgets").
        self._patterns = [
            (kw, re.compile(r"\b" + re.escape(kw) + r"(?:s|es)?\b")) for kw in self.keywords
        ]

    def score(self, normalized_text):
        """Sum of the lengths of all keywords found (longer = more specific = higher score)."""
        if self.max_words and len(normalized_text.split()) > self.max_words:
            return 0
        return sum(len(kw) for kw, pattern in self._patterns if pattern.search(normalized_text))


def _join(lines):
    return "\n".join(lines) if isinstance(lines, list) else str(lines)


def load_rules(path=DEFAULT_RULES_PATH):
    """Read and validate rules.json. Returns (meta, [Rule, ...])."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        raise RulesError(f"Rules file not found: {path}")
    except json.JSONDecodeError as exc:
        raise RulesError(f"rules.json is not valid JSON: {exc}")

    meta = data.get("meta", {})
    for key in ("welcome", "fallback", "default_quick_replies"):
        if key not in meta:
            raise RulesError(f"rules.json: 'meta' is missing '{key}'")

    rules, seen = [], set()
    for index, item in enumerate(data.get("rules", []), start=1):
        for key in ("id", "keywords", "response"):
            if not item.get(key):
                raise RulesError(f"rules.json: rule #{index} is missing '{key}'")
        if item["id"] in seen:
            raise RulesError(f"rules.json: duplicate rule id '{item['id']}'")
        seen.add(item["id"])
        rules.append(Rule(item))
    if not rules:
        raise RulesError("rules.json contains no rules")
    return meta, rules


class FinanceChatbot:
    def __init__(self, rules_path=DEFAULT_RULES_PATH):
        self.meta, self.rules = load_rules(rules_path)
        self.default_quick_replies = self.meta["default_quick_replies"]

    # ------------------------------------------------------------------ public API
    def welcome(self):
        """First message shown on page load / after a reset."""
        return self._build(_join(self.meta["welcome"]), None, {}, "welcome")

    def reply(self, message, state=None):
        """Main entry point. Never raises: any problem becomes a friendly message."""
        try:
            return self._reply(message, state)
        except Exception:  # safety net so one bad input can't crash the chatbot
            log.exception("Unexpected error while handling message")
            return self._build(_join(self.meta.get("error", self.meta["fallback"])), None, {}, "error")

    # ------------------------------------------------------------------ internals
    def _reply(self, message, state):
        state = self._clean_state(state)

        # Input validation
        if not isinstance(message, str) or not message.strip():
            return self._build("Please type a message so I can help. 🙂", ["Help"] if not state else ["Cancel"], state, "empty")
        message = message.strip()
        if len(message) > MAX_MESSAGE_LENGTH:
            return self._build(
                f"That message is too long (max {MAX_MESSAGE_LENGTH} characters). Please shorten it.",
                None, state, "too_long",
            )

        best = self._match(normalize(message))

        # A step-by-step calculation is waiting for a number
        if state.get("awaiting"):
            return self._continue_calculation(message, best, state)

        # Rule 5: income and/or expenses typed inside a sentence
        try:
            income, expenses = extract_income_expenses(message)
        except CalculationError as exc:
            return self._build(f"⚠️ {exc}", None, {}, "calc_error")

        if income is not None and expenses is not None:
            return self._balance_reply(income, expenses)

        only_one = (income is not None) != (expenses is not None)
        if only_one and (best is None or best.type == "calculator" or best.amount_aware):
            known = {"income": str(income)} if income is not None else {"expenses": str(expenses)}
            return self._ask_next(known)

        # Rule 6: unknown question
        if best is None:
            return self._build(_join(self.meta["fallback"]), None, {}, "fallback")

        if best.type == "calculator":
            return self._ask_next({})
        return self._rule_reply(best)

    def _match(self, normalized_text):
        """Return the best-scoring rule, or None."""
        best, best_score = None, 0
        for rule in self.rules:              # file order = priority when scores tie
            score = rule.score(normalized_text)
            if score > best_score:
                best, best_score = rule, score
        return best

    def _rule_reply(self, rule):
        if rule.type == "reset":
            return self.welcome()
        return self._build(_join(rule.response), rule.quick_replies, {}, rule.id)

    # ---- balance calculation (step by step or all at once) ----
    def _ask_next(self, known):
        """Ask for whichever of income / expenses is still missing."""
        missing = "income" if "income" not in known else "expenses"
        step = len(known) + 1
        head = "Let's calculate your remaining balance. 🧮\n" if not known else f"Got it: {missing_label(known)}.\n"
        question = (
            f"**Step {step} of 2:** what is your total {missing} for the period? "
            "Type a number only (for example 1000)."
        )
        state = dict(known, awaiting=missing)
        return self._build(head + question, ["Cancel"], state, "calculator")

    def _continue_calculation(self, message, best, state):
        norm = normalize(message)
        if norm in CANCEL_WORDS or norm.startswith("cancel"):
            return self._build("Okay, calculation cancelled. What would you like to do next?", None, {}, "calc_cancel")

        try:
            amount = parse_amount(message)
        except CalculationError as exc:
            return self._build(f"⚠️ {exc}", ["Cancel"], state, "calc_error")

        if amount is None:
            # No number: if it matches another topic, answer it and leave the calculation
            if best is not None and best.type != "calculator":
                return self._rule_reply(best)
            return self._build(
                f"I need a number for your total {state['awaiting']} (for example 1000), or type Cancel.",
                ["Cancel"], state, "calc_error",
            )

        known = {k: state[k] for k in ("income", "expenses") if k in state}
        known[state["awaiting"]] = str(amount)
        if "income" in known and "expenses" in known:
            return self._balance_reply(known["income"], known["expenses"])
        return self._ask_next(known)

    def _balance_reply(self, income, expenses):
        result = calculate_balance(income, expenses)
        quick = ["Calculate another balance", "How do I create a budget?", "How can I save money?"]
        return self._build(format_balance_report(result), quick, {}, "calculation")

    # ---- helpers ----
    @staticmethod
    def _clean_state(state):
        """Never trust state sent by the browser: keep only known keys with valid values."""
        clean = {}
        if isinstance(state, dict):
            if state.get("awaiting") in ("income", "expenses"):
                clean["awaiting"] = state["awaiting"]
            for key in ("income", "expenses"):
                try:
                    if key in state:
                        parse_amount(str(state[key]))  # re-validate
                        clean[key] = str(state[key])
                except CalculationError:
                    pass
            if "awaiting" in clean and clean["awaiting"] in clean:
                del clean[clean["awaiting"]]
        return clean if "awaiting" in clean else {}

    def _build(self, text, quick_replies, state, rule_id):
        return {
            "reply": text,
            "quick_replies": quick_replies if quick_replies else list(self.default_quick_replies),
            "state": state,
            "rule_id": rule_id,
        }


def missing_label(known):
    """'income 1,000.00' / 'expenses 600.00' for the confirmation line."""
    key = "income" if "income" in known else "expenses"
    return f"{key} = {money(known[key])}"
