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
NOTHING_LEFT_OF_BILL = "Nothing is left to pay of this bill."
# A hand-back goes to another holder (B28).
HAND_TO_YOURSELF = "You can't hand money to yourself."
# {fund}: as in NOT_A_HOLDER.
NOT_A_GIVER = "Only someone who holds {fund} can give its money."
# Paying a member back from the home fund cash you hold (FR-17).
REFUND_FOR_STAFF = "Only the owner or a manager refunds a member."
REFUND_TO_YOURSELF = "You can't refund yourself."
# {fund}: as in NOT_A_HOLDER.
REFUND_MORE_THAN_HELD = "You can't refund more than the cash you hold of {fund}."
# Moving cash between the funds (B31).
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
POCKET_FOR_OTHERS = "Groceries for someone else are paid from their pocket."
NOT_CONFIRMER = "Only the owner or a manager confirms this."
NOT_RECEIVER = "Only {name}, who got the money, confirms this."
# Money someone else put in for them: they confirm before the holder (B68).
NOT_THEIRS = "Only {name}, whose money it is, confirms this first."
NOT_SENDER = "Only its sender withdraws an entry."
NOT_SENDER_AGAIN = "Only its sender sends an entry again."
NEW_RECEIPT = "Add a new receipt to send it again."
# Editing waiting groceries (B41).
NOT_YOUR_EDIT = "Only its sender, the owner or a manager edits an entry."
GROCERIES_ONLY = "Only groceries can be {what}."
# A payment's edit sent for an entry of another kind (B8).
NOT_A_PAYMENT = "This entry isn't a payment."
NOT_A_BILL_PAID = "This entry isn't a bill paid."
# Deleting groceries (B42).
NOT_YOUR_DELETE = (
    "Only the owner or a manager deletes this; its sender only while it waits."
)
NOT_WAITING = "This entry is already {status}."
ENTRY_EDITED = "This entry was edited after you opened it. Check it, then confirm."
ENTRY_NOT_FOUND = "Entry not found."
# Expenses comes this many at a time (Phase 5, B82).
PAGE_ROWS = 30
NOT_A_CURSOR = "Can't read more from here. Open the page again."
# Home's Your entries: my entries rejected or deleted this many days back (B44).
ENTRY_UPDATES_DAYS = 30
FUND_NOT_FOUND = "Fund not found."
# {fund}: "the grocery fund", "the home fund" or a new fund's name.
NOT_A_HOLDER = "{name} doesn't hold {fund}."

# New funds (Phase 5, B127 to B137).

# A new fund's name: 1 to 40 characters.
FUND_NAME_MAX = 40
FUND_NAME_TAKEN = "There's already a fund called {name}."
NEW_FUND_FOR_STAFF = "Only the owner or a manager makes a new fund."
STARTING_FUNDS_STAY = "The grocery fund and the home fund can't be renamed or closed."
FUND_CLOSED = "{name} is closed. It takes no money."
# Money back from what it paid for would go into it (B151).
PAID_BY_CLOSED_FUND = "{name} is closed, so what it paid for can't change."
FUND_HAS_MONEY = (
    "{name} still has ৳{amount}. Move it to another fund or refund it first."
)
# Someone still has money given from it (B151).
FUND_HAS_GIVEN = (
    "{name} still has ৳{amount} of {fund}. It must be spent or handed back first."
)
FUND_HAS_WAITING = "Money in {name} is still waiting to be confirmed."

# Bills, payments, returns and corrections (Phase 5).

# A payment's transaction ID: 1 to 40 characters (B3).
TRANSACTION_REF_MAX = 40
# What money paid into a fund says about itself (B3).
PURPOSE_NEEDED = "A payment into the home fund needs a purpose."
METHOD_NEEDED = "A payment into {fund} needs a method."
NO_PURPOSE = "Money put into the grocery fund has no purpose."
# A new fund's name says it (B132).
NAME_SAYS_PURPOSE = "Money put into {name} doesn't say what it is for."
WORDS_NOT_GENERAL = "Only a general payment has its own words."
TRANSACTION_WITHOUT_METHOD = "Say how it was paid to give a transaction ID."
# Paying a bill past what is left of it (B16, B20).
MORE_THAN_BILL_LEFT = "Can't pay more than is left of this bill."
# A return past what is left of the entry (B35).
MORE_THAN_LEFT_TO_RETURN = "Can't return more than is left on this entry."
# Who records a return (B34).
NOT_PAYER_RETURN = "Only who paid for it, the owner or a manager records its return."
# What can go back to the shop (B38).
NOT_RETURNABLE = "Only confirmed groceries or a bill paid on the spot can be returned."
# A return dated before what it gives back was bought (B34).
RETURN_BEFORE_ENTRY = "A return can't be dated before its entry."
# Groceries a return was recorded on stay, so its return keeps its entry (B36).
HAS_RETURNS = "Groceries with a return can't be deleted."
# An exchange for something dearer than what went back (B35).
TAKEN_ABOVE_RETURNED = (
    "What was taken can't cost more than what was returned; "
    "add the extra as a new entry."
)
# A correction with a new amount, or a resent entry (B28, B39).
NEW_RECEIPT_NEEDED = "A new amount needs a new receipt."
# Lowering a confirmed payment in (B44).
BELOW_ZERO = "{name} would hold less than ৳0."
# A member's correction keeps its source, shared part and holder (B41).
# Expenses' Paid from is one or the other (B148).
SOURCE_OR_FUND = "Send whose money it was or the fund, not both."
KEEPS_SOURCE = "A correction keeps where it was paid from and who got it."
# Only a bill paid on the spot changes its category (B42).
BILL_KEEPS_CATEGORY = "A payment toward a bill keeps its bill's category."
# A correction's body sent for an entry of another kind (B39).
OTHER_KIND = "This correction is for another kind of entry."
SAY_WHAT_WAS_PAID = "Say what was paid."
# Priced items are for bills paid on the spot (Phase 5, B56).
OWED_BILL_NO_ITEMS = "A bill the home owes is paid with an amount."
# What can be corrected, and by whom (B45).
NOT_YOUR_CORRECTION = "Only whose entry it is, the owner or a manager corrects it."
NOT_CORRECTABLE = "Only confirmed groceries, bills paid and payments can be corrected."
RETURNED_NOT_CORRECTED = "An entry with a return can't be corrected."
CORRECTION_NOT_EDITED = "A correction isn't edited; withdraw it and send a new one."
CORRECTION_PENDING = "A correction of this entry is waiting."
ONLY_CURRENT_DELETED = "Only the version that counts can be deleted."
# One waiting correction per entry (B43).
CORRECTION_WAITING = "Only one correction can wait at a time."
# A bill of a removed category, or for a month out of range (B10).
CATEGORY_REMOVED = "{name} was removed; choose a current bill."
BILL_BEFORE_FIRST_MONTH = "A bill can be added from {first}."
BILL_AFTER_NEXT_MONTH = "A bill can be added up to {last}."
BILL_NOT_FOUND = "Bill not found."
BILL_REMOVED = "This bill was removed."
# Lowering or removing a bill with payments on it (B18).
BILL_BELOW_PAID = "This bill can't be less than the ৳{amount} paid or waiting on it."
BILL_HAS_PAYMENTS = "Something is paid or waiting on this bill; it can't be removed."
BILL_ALREADY_REMOVED = "This bill is already removed."
# A member records the bills they paid; the owner or a manager anyone's (B24).
NOT_YOUR_BILL = "Only the owner or a manager records a bill someone else paid."
# Contacts are theirs too: whom an expense is paid to (Phase 5, B101).
NEW_PAID_TO_FOR_STAFF = "Only the owner or a manager adds someone new to Contacts."
# Anyone pays a one-off; our bills are the owner's and managers' (Phase 5, B59).
NEW_BILL_FOR_STAFF = "Only the owner or a manager saves a new bill to our bills."

# An expense paid by several people (Phase 5, B157 to B171).

# An expense has at most this many parts.
PARTS_MAX = 10
PARTS_ADD_UP = "The parts must add up to the total."
# {part}: "Rabbi's pocket", "Rabbi's cash of the grocery fund" or "Rabbi's money
# given from the grocery fund".
PART_TWICE = "{part} is listed twice."
OTHERS_POCKET_ONLY = (
    "You can add another member's pocket only. "
    "Ask them to add what they paid from a fund."
)
# {fund}: as in NOT_A_HOLDER.
HOLDS_ONLY = "{name} holds only ৳{amount} of {fund}."
GIVEN_ONLY = "{name} has only ৳{amount} left of the money given from {fund}."
PART_KEEPS_THE_REST = (
    "The date, name, items and bill belong to the whole expense, "
    "so a part can't change them."
)
NOT_IN_PARTS = "This expense has one payer. Correct all of it."
