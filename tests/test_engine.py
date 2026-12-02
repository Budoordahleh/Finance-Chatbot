"""Tests for the rule engine. Run with:  pytest -v"""
import json

import pytest

from chatbot import FinanceChatbot, RulesError
from chatbot.calculator import CalculationError, calculate_balance, parse_amount
from chatbot.engine import load_rules

bot = FinanceChatbot()


# ---- question -> expected rule (the questions from the project brief + extras) ----
@pytest.mark.parametrize(
    "question, expected_rule",
    [
        ("What is income?", "income"),
        ("What are expenses?", "expenses"),
        ("How can I create a monthly budget?", "budgeting"),
        ("How can I save money?", "savings"),
        ("What is the difference between assets and liabilities?", "assets_liabilities"),
        ("WHAT IS INCOME???", "income"),                 # upper case / punctuation
        ("tell me about my salary", "income"),
        ("How do I track my expenses?", "expenses"),
        ("What is a balance sheet?", "financial_reports"),  # longer keyword beats 'balance'
        ("Explain the income statement", "financial_reports"),
        ("Tell me about the 50/30/20 rule", "rule_50_30_20"),
        ("What is net worth?", "net_worth"),
        ("How big should my emergency fund be?", "emergency_fund"),
        ("How do I pay off my debt?", "debt"),
        ("What is compound interest?", "interest"),
        ("What is inflation?", "inflation"),
        ("Should I invest in stocks?", "investing"),
        ("hello", "greeting"),
        ("thanks!", "thanks"),
        ("bye", "goodbye"),
        ("help", "help"),
        ("can you calculate something for me", "calculator"),
    ],
)
def test_rule_matching(question, expected_rule):
    assert bot.reply(question)["rule_id"] == expected_rule


# ---- Rule 6: unknown / unrelated questions ----
@pytest.mark.parametrize(
    "question",
    ["What is the weather today?", "Who won the football match?", "Tell me a joke", "asdfgh", "؟؟؟", "this is nothing"],
)
def test_unknown_questions_use_fallback(question):
    reply = bot.reply(question)
    assert reply["rule_id"] == "fallback"
    assert "rephrase" in reply["reply"].lower()
    assert reply["quick_replies"]            # topics are offered


def test_greeting_only_matches_short_messages():
    # 'hi' inside a long unrelated sentence must not trigger the greeting
    assert bot.reply("hi, what is the weather like in the city today")["rule_id"] == "fallback"


# ---- Rule 5: balance calculation ----
def test_balance_from_one_sentence():
    reply = bot.reply("My income is 1000 and my expenses are 600. What is my remaining balance?")
    assert reply["rule_id"] == "calculation"
    assert "Remaining balance: 400.00" in reply["reply"]
    assert reply["state"] == {}


@pytest.mark.parametrize(
    "text, balance",
    [
        ("income 1000 expenses 600", "400.00"),
        ("My expenses are 600 and my income is 1000", "400.00"),
        ("I earn 3,000.50 and spend 1,200.25", "1,800.25"),
        ("income of $2500, expenses of $2500", "0.00"),
        ("income is 500 and expenses are 800", "-300.00"),
        ("income 0.1 expenses 0.3", "-0.20"),            # exact decimal maths
    ],
)
def test_balance_variants(text, balance):
    assert f"Remaining balance: {balance}" in bot.reply(text)["reply"]


def test_deficit_and_surplus_feedback():
    assert "more than you earn" in bot.reply("income 500 expenses 800")["reply"]
    assert "breaking even" in bot.reply("income 500 expenses 500")["reply"]
    assert "20% savings target" in bot.reply("income 1000 expenses 600")["reply"]
    assert "at least 20%" in bot.reply("income 1000 expenses 950")["reply"]


def test_zero_income_does_not_crash():
    reply = bot.reply("income 0 expenses 100")
    assert "Remaining balance: -100.00" in reply["reply"]


@pytest.mark.parametrize(
    "text, fragment",
    [
        ("income -500 expenses 100", "negative"),
        ("income 5k expenses 100", "full number"),
        ("income 99999999999999999 expenses 1", "too large"),
    ],
)
def test_invalid_amounts_are_rejected(text, fragment):
    reply = bot.reply(text)
    assert reply["rule_id"] == "calc_error"
    assert fragment in reply["reply"]


# ---- step-by-step calculation flow ----
def test_step_by_step_flow():
    r1 = bot.reply("Calculate my balance")
    assert r1["state"] == {"awaiting": "income"}
    r2 = bot.reply("1000", r1["state"])
    assert r2["state"]["awaiting"] == "expenses" and r2["state"]["income"] == "1000"
    r3 = bot.reply("$600", r2["state"])
    assert r3["rule_id"] == "calculation" and "400.00" in r3["reply"] and r3["state"] == {}


def test_partial_sentence_asks_for_missing_value():
    r1 = bot.reply("my income is 2000")
    assert r1["state"] == {"income": "2000", "awaiting": "expenses"}
    assert "1,800.00" in bot.reply("200", r1["state"])["reply"]


def test_flow_validation_cancel_and_topic_switch():
    state = bot.reply("Calculate my balance")["state"]
    assert bot.reply("abc", state)["state"] == state                     # re-prompt, keep state
    assert "negative" in bot.reply("-5", state)["reply"]
    assert bot.reply("1 and 2", state)["rule_id"] == "calc_error"        # two numbers
    assert bot.reply("cancel", state)["state"] == {}
    assert bot.reply("What is income?", state)["rule_id"] == "income"    # leaves the flow
    assert bot.reply("What is income?", state)["state"] == {}


def test_hijacked_state_is_ignored():
    for bad in ({"awaiting": "<script>"}, {"awaiting": "income", "income": "abc"}, "string", 42, [1]):
        assert bot.reply("What is income?", bad)["rule_id"] == "income"


# ---- robustness ----
@pytest.mark.parametrize("bad", [None, "", "   ", 123, ["x"], "x" * 501])
def test_bad_messages_never_crash(bad):
    reply = bot.reply(bad)
    assert isinstance(reply["reply"], str) and reply["reply"]


def test_welcome_and_reset():
    assert bot.welcome()["rule_id"] == "welcome"
    assert bot.reply("reset")["rule_id"] == "welcome"


# ---- calculator unit tests ----
def test_calculate_balance_percentages():
    result = calculate_balance("1000", "600")
    assert (result["balance"], str(result["savings_rate"])) == (400, "40.0")
    assert calculate_balance(0, 0)["savings_rate"] is None


def test_parse_amount():
    assert parse_amount("hello") is None
    assert str(parse_amount("1,250.50")) == "1250.50"
    with pytest.raises(CalculationError):
        parse_amount("1 2")


# ---- rules file integrity ----
def test_every_quick_reply_leads_somewhere_useful():
    """Buttons must never lead to the 'I don't understand' answer."""
    labels = set(bot.default_quick_replies)
    for rule in bot.rules:
        labels.update(rule.quick_replies)
    for label in sorted(labels):
        assert bot.reply(label)["rule_id"] != "fallback", label


def test_every_rule_answers_its_own_keywords():
    for rule in bot.rules:
        for keyword in rule.keywords:
            assert bot._match(keyword) is not None, (rule.id, keyword)


def test_bad_rules_files_give_clear_errors(tmp_path):
    with pytest.raises(RulesError):
        load_rules(tmp_path / "missing.json")
    broken = tmp_path / "broken.json"
    broken.write_text("{ not json")
    with pytest.raises(RulesError):
        load_rules(broken)
    incomplete = tmp_path / "incomplete.json"
    incomplete.write_text(json.dumps({"meta": {"welcome": "x", "fallback": "y", "default_quick_replies": []},
                                      "rules": [{"id": "a", "keywords": ["k"]}]}))
    with pytest.raises(RulesError, match="response"):
        load_rules(incomplete)
