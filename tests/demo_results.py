"""Prints the brief's test questions with the real chatbot answers.  python tests/demo_results.py"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from chatbot import FinanceChatbot

QUESTIONS = [
    ("What is income?", "income"),
    ("What are expenses?", "expenses"),
    ("How can I create a monthly budget?", "budgeting"),
    ("How can I save money?", "savings"),
    ("My income is 1000 and my expenses are 600. What is my remaining balance?", "calculation"),
    ("What is the difference between assets and liabilities?", "assets_liabilities"),
    ("What is the weather today?", "fallback"),
    ("Who won the football match?", "fallback"),
]
bot = FinanceChatbot()
passed = 0
for question, expected in QUESTIONS:
    reply = bot.reply(question)
    ok = reply["rule_id"] == expected
    passed += ok
    print(f"### {'PASS' if ok else 'FAIL'}: {question}\nExpected rule: `{expected}` | Matched rule: `{reply['rule_id']}`\n")
    print("```\n" + reply["reply"] + "\n```\n")
print(f"**{passed}/{len(QUESTIONS)} brief questions matched the expected rule.**")
