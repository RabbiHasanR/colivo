from decimal import Decimal

# Groceries and funds (Phase 4, FR-68 to FR-70, FR-104, FR-105).

# The grocery fund shows "Running low" when its cash is under this (B23).
GROCERY_FUND_LOW = Decimal(500)

# Spending, giving or handing over more than you hold (B20, B26, B30).
NOT_ENOUGH_MONEY = "Can't save: not enough money."
GIVE_MORE_THAN_HELD = "You can't give more than the cash you hold."
SEND_MORE_THAN_HELD = "Can't send: more than you hold."
# Money given stays your own cash (B26).
GIVE_TO_YOURSELF = "You can't give money to yourself."
# Phase 5 gives money for a bill from the home fund.
GIVEN_FROM_GROCERY_FUND = "Grocery money is given from the grocery fund."
# A hand-back goes to another holder (B28).
HAND_TO_YOURSELF = "You can't hand money to yourself."
NOT_A_GIVER = "Only a grocery fund holder gives grocery money."
# Moving cash between the grocery fund and the home fund (B31).
MOVE_FOR_STAFF = "Only the owner or a manager moves cash between the funds."

# Removing a holder who still holds cash (B32).
STILL_HOLDS = "{name} still holds ৳{amount}. They hand it over first."

# Groceries' items, a note and a reject note: 1 to 200 characters (FR-91).
NOTE_MAX = 200
# A grocery item's name, and how many items one entry has at most (B38).
ITEM_NAME_MAX = 100
ITEMS_MAX = 50
NOT_CURRENT_MEMBER = "{name} isn't a current member."
OWN_ENTRY = "Someone else confirms your own entry."
RECEIPT_USED = "That receipt is already on another entry."
# {what}: "Groceries", "Money put in", "Money given" or "A hand-back".
AFTER_TODAY = "{what} can't be dated after today."
BEFORE_FIRST_MONTH = "{what} can be recorded from {first}."
ID_USED = "That entry was already saved with other details."
NOT_YOUR_GROCERIES = "Only the owner or a manager records groceries for someone else."
NOT_CONFIRMER = "Only the owner or a manager confirms this."
NOT_RECEIVER = "Only {name}, who got the money, confirms this."
# Money someone else put in for them: they confirm before the holder (B68).
NOT_THEIRS = "Only {name}, whose money it is, confirms this first."
NOT_SENDER = "Only its sender withdraws an entry."
# Editing waiting groceries (B41).
NOT_YOUR_EDIT = "Only its sender, the owner or a manager edits an entry."
GROCERIES_ONLY = "Only groceries can be {what}."
# Deleting groceries (B42).
NOT_YOUR_DELETE = (
    "Only the owner or a manager deletes this; its sender only while it waits."
)
NOT_WAITING = "This entry is already {status}."
ENTRY_EDITED = "This entry was edited after you opened it. Check it, then confirm."
ENTRY_NOT_FOUND = "Entry not found."
# Home's Your entries: my entries rejected or deleted this many days back (B44).
ENTRY_UPDATES_DAYS = 30
FUND_NOT_FOUND = "Fund not found."
# Phase 5 lets money be put into the home fund too.
GROCERY_FUND_ONLY = "Money is put into the grocery fund."
# {fund}: "grocery fund" or "home fund".
NOT_A_HOLDER = "{name} doesn't hold the {fund}."
