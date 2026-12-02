"""Optional: talk to the chatbot in the terminal (no web server needed).  python cli.py"""
from chatbot import FinanceChatbot

bot = FinanceChatbot()
reply = bot.welcome()
state = {}
print("FinBot (type 'quit' to leave)\n")
while True:
    print("FinBot:", reply["reply"], "\n  [", " | ".join(reply["quick_replies"]), "]\n")
    state = reply["state"]
    try:
        text = input("You: ")
    except (EOFError, KeyboardInterrupt):
        break
    if text.strip().lower() in {"quit", "exit"} and not state:
        break
    reply = bot.reply(text, state)
