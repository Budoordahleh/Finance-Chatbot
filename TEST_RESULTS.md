# Test results

Generated on 2026-12-02 with Python 3.12.3.

## 1. Automated tests (pytest)

```
.......................................................................  [100%]
71 passed in 0.15s
```

## 2. Questions from the project brief

### PASS: What is income?
Expected rule: `income` | Matched rule: `income`

```
**Income** is all the money you receive over a period of time (usually a month).

Common types:
• **Earned income**: salary, wages, bonuses, freelance work
• **Passive income**: rent, interest, dividends
• **Other income**: pensions, benefits, gifts

**Gross income** is before taxes; **net income** is what you actually take home.
💡 Always use your **net** income when you build a budget.
```

### PASS: What are expenses?
Expected rule: `expenses` | Matched rule: `expenses`

```
**Expenses** are the money you spend. The main categories are:
• **Fixed**: rent, loan payments, insurance (same every month)
• **Variable**: groceries, fuel, utilities (change every month)
• **Discretionary (wants)**: dining out, entertainment, hobbies
• **Irregular**: annual fees, repairs, gifts (plan for them monthly)

💡 To manage expenses: write down every purchase for 30 days, group them by category, then cut the discretionary ones first.
```

### PASS: How can I create a monthly budget?
Expected rule: `budgeting` | Matched rule: `budgeting`

```
**How to create a simple monthly budget:**
1. Add up your **net monthly income**.
2. List your **fixed expenses** (rent, loans, insurance).
3. List your **variable expenses** (food, transport, utilities).
4. Set a **savings goal** and treat it like a bill.
5. Subtract total expenses and savings from income. The result should be zero or more.
6. **Review** at the end of the month and adjust.

Want a ready-made split? Ask me about the 50/30/20 rule.
```

### PASS: How can I save money?
Expected rule: `savings` | Matched rule: `savings`

```
**Ways to save money:**
• **Pay yourself first**: move money to savings as soon as you are paid.
• **Automate** a fixed transfer every month.
• **Set a goal** with an amount and a date (for example 1200 in 12 months = 100 per month).
• **Cut small leaks**: unused subscriptions, impulse buys.
• **Build an emergency fund** of 3 to 6 months of expenses.
• **Wait 24 hours** before non-essential purchases.

A common target is saving **20% of your income**.
```

### PASS: My income is 1000 and my expenses are 600. What is my remaining balance?
Expected rule: `calculation` | Matched rule: `calculation`

```
🧮 **Your balance summary**
• Total income: 1,000.00
• Total expenses: 600.00
• **Remaining balance: 400.00**

Formula: Remaining Balance = Total Income - Total Expenses

You spend 60.0% of your income and keep 40.0%.
✅ Great! You are at or above the common 20% savings target.
```

### PASS: What is the difference between assets and liabilities?
Expected rule: `assets_liabilities` | Matched rule: `assets_liabilities`

```
**Assets** are things you own that have value. **Liabilities** are money you owe.

• **Assets**: cash, bank accounts, investments, property, a car
• **Liabilities**: loans, mortgage, credit card balances, unpaid bills

**Key difference:** assets put value in your pocket; liabilities take value out.
**Net Worth = Total Assets - Total Liabilities**
```

### PASS: What is the weather today?
Expected rule: `fallback` | Matched rule: `fallback`

```
Sorry, I didn't understand that. 🤔
Could you rephrase your question, or choose one of the topics below?
```

### PASS: Who won the football match?
Expected rule: `fallback` | Matched rule: `fallback`

```
Sorry, I didn't understand that. 🤔
Could you rephrase your question, or choose one of the topics below?
```

**8/8 brief questions matched the expected rule.**
