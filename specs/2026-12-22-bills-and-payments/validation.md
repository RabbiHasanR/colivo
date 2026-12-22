# Phase 5 — Bills and Payments: Validation

Setup from a clean checkout: `cp .env.example .env`, `docker compose up -d`,
`cd backend && uv sync && uv run alembic upgrade head`,
`cd web && pnpm install --frozen-lockfile`. `alembic upgrade head` must
apply this phase's migrations cleanly to a Phase 4 database that has two
homes, groceries (waiting, confirmed, rejected, deleted, with priced items),
money put in, money given, handovers between holders and between funds, and
fund keepers; every Phase 4 entry is unchanged and its money put in has no
purpose.

## Behaviours

**Gate 1** of [testing-workflow.md](../testing-workflow.md#spec-time-feature-spec).
Money results match the October 2026 spreadsheet to the paisa (B22). Phase 1
to 4 behaviours still hold, except that B31 lets a member record groceries
another member bought (Phase 4 refused it with 403).

### Payments into the home fund and I paid (group 2)

- B1 — A member reports rent, prepaid utilities, postpaid utilities or a
  general payment on I paid: date, amount, method (cash, bKash, Nagad,
  bank), an optional transaction ID, a receipt and who got the money, from
  the home fund's holders. It waits for that holder. [backend] [web]
- B2 — The holder who got it confirms it, or rejects it with a reason. Once
  confirmed it counts in their home fund cash and in the member's **I paid**
  on Home; a waiting or rejected payment counts in neither. [backend] [web]
- B3 — Money paid into the home fund needs a purpose and money put into the
  grocery fund has none (400). A payment in needs a method, and a
  transaction ID is at most 40 characters and only with a method (422).
  [backend]
- B4 — I paid is one page for every purpose: rent, prepaid utilities,
  postpaid utilities, general payment, money put into the grocery fund and
  groceries I bought, the last two with Phase 4's rules. It says who
  confirms, or "Saved right away" for the owner and managers. [web]
- B5 — I paid's **My recent** lists my entries this month, latest first,
  with their status, each opening its entry page. [web]
- B6 — The owner or a manager records a payment for any current member on
  Record a payment. Received by themselves, it is saved confirmed. Received
  by another holder, the member confirms first and then that holder.
  [backend] [web]
- B7 — Record a payment's Recent payments, and the Funds page's Money put
  in, show each payment's purpose and method. [backend] [web]
- B8 — The sender, the owner or a manager edits a payment in while it
  waits; the history shows the old and new values. [backend] [web]
- B9 — Removing a holder (the Manager or fund keeper role, or deactivating)
  is refused while a payment into the home fund waits for their
  confirmation. [backend]

### Bills and Bills to pay (group 3)

- B10 — The owner or a manager adds a bill not paid yet on Expenses → Bills
  (bill, month, amount, optional due date and note). It shows on Bills to
  pay. [backend] [web]
- B11 — The owner or a manager adds a bill paid on the spot: by a member
  from their pocket (credited to them), or by a home fund holder from the
  cash they hold, alone or with their pocket. It has a receipt and records
  Paid to (the bill's contact by default), and it is saved confirmed.
  [backend] [web]
- B12 — Expenses → Bills lists the month's bills: owed bills with what is
  paid, waiting and left and their status (Not paid, Part paid, Paid), and
  bills paid on the spot with their status, plus the month's bills total.
  [backend] [web]
- B13 — Bills to pay lists the month's bills with something left, each with
  its class, due date, Paid to's name and primary phone and the amount
  left; earlier months' unpaid bills under "From \<month>"; the total per
  class and in all; and what was already paid this month and by whom.
  [backend] [web]
- B14 — While a month has no Landlord rent bill or bill paid, Bills to pay
  shows Landlord rent from the home's rent. The same goes for each bill
  with a default estimate: it shows at its estimate, tagged **Estimated**.
  Once a bill of that kind is entered or paid that month, the line goes.
  [backend] [web]
- B15 — Bills to pay shows the home fund's free-to-spend cash (every
  holder's home fund cash until Phase 7) and, when the bills to pay are
  more, how much the home is short by. [backend] [web]
- B16 — A home fund holder pays a bill with **Mark paid** from the cash
  they hold. It can't be more than they hold nor more than is left of the
  bill, and it names whom it was paid to. The owner's or a manager's
  payment is saved confirmed; a fund keeper's waits for the owner or a
  manager, its cash locked meanwhile. A bill with nothing left shows Paid.
  [backend] [web]
- B17 — **Mark paid** on a worked-out Landlord rent or estimate line first
  asks the actual amount, which becomes the month's bill. [backend] [web]
- B18 — The owner or a manager changes a bill's amount, due date or note,
  never below what is paid or waiting on it. They remove a bill only while
  nothing on it is paid or waiting. Both are kept in its history.
  [backend] [web]
- B19 — A bill's amount is above ৳0 and its month is a month's 1st; a bill
  paid always names its bill and has a receipt; only bills have Paid to.
  Anything else is refused (422, and by the database). [backend]
- B20 — Two payments of one bill sent at once can't together pay more than
  is left of it. [backend]
- B21 — Bills are paid only from the home fund and the payer's pocket: a
  bill paid from the grocery fund is refused (400). Members read Expenses →
  Bills and Bills to pay without the buttons; a member adding, changing or
  removing a bill is refused (403). [backend] [web]
- B22 — October 2026: Rabbi's ৳3,690 of groceries from his pocket, the
  ৳1,050 internet bill he paid and his ৳6,670 rent payment give his **I
  paid** ৳11,410.00, matching the spreadsheet to the paisa. [backend]

### Money given for a bill and I paid a bill (group 4)

- B23 — A home fund holder gives money to a member to pay a bill (Give
  money → To pay a bill): which bill, who will pay it and how much. It can't
  be more than they hold nor more than free to spend. The member confirms
  it before spending it. [backend] [web]
- B24 — The member reports the bill paid on I paid a bill, from the money
  given, their pocket or both, in one entry with one receipt. The given part
  can't be more than is left of the money given; only the pocket part is
  credited. It waits for the owner or a manager. Once confirmed, the bill's
  amount left drops, and it shows Paid when nothing is left. [backend] [web]
- B25 — A member reports a bill they paid on the spot (bill, what it was,
  amount, Paid to, receipt), from their pocket or money given from the home
  fund. It waits for the owner or a manager and never counts toward the
  cost per meal. [backend] [web]
- B26 — Money given for a bill that is left over is handed back to a home
  fund holder, who confirms it. [backend] [web]
- B27 — Give money's Money with members now, the Funds page and Home's
  Money given to you list money given for a bill with its bill; Home's has
  **Pay ›**. [backend] [web]

### Fix and resend, groceries for another member (group 5)

- B28 — The sender of rejected groceries, a rejected payment in or a
  rejected bill paid fixes it and sends it again with a new receipt. It
  waits again, and its history keeps the rejection with its reason.
  [backend] [web]
- B29 — Sending a rejected entry again with its old receipt is refused
  (400); only its sender can (403). [backend]
- B30 — The reject dialog says the sender can fix it and send it again.
  [web]
- B31 — A member records groceries another current member bought, from the
  buyer's pocket. The owner or a manager confirms them, never the sender.
  [backend] [web]
- B32 — Groceries recorded for another member can't be paid from a fund or
  money given (400). [backend]
- B33 — The buyer sees groceries someone recorded for them on Your entries
  when they are added, and the buyer and the sender see them once
  confirmed or rejected. [backend] [web]

### Return or exchange (group 6)

- B34 — The person who paid, or the owner or a manager, records a return
  or exchange on confirmed groceries or a confirmed bill paid on the spot.
  It has: value returned, optionally what was taken instead with its price
  and its own receipt, a reason and the shop's slip or a photo. It waits
  for the owner or a manager, or is saved confirmed when they record it.
  [backend] [web]
- B35 — A return can't be more than is left of the entry after its earlier
  returns, waiting ones included, even with two sent at once. Taking
  something instead can't be more than the value returned, and needs its
  own receipt. [backend] [web]
- B36 — Once a return is confirmed, the entry counts its amount less the
  money back (returned − taken instead) in the cost per meal or the bills
  total, and shows "Returned ৳450" linked to the return. A waiting or
  rejected return changes nothing. Example (FR-102): ৳800 of wire from
  Rahim's pocket, returned for a ৳350 plug with ৳450 back, counts ৳350 and
  credits Rahim ৳350. [backend] [web]
- B37 — Money back lowers the payer's pocket part first. Any shared part
  that comes back returns to the cash it came from (the fund cash they hold,
  or money given to them), and money given goes back to a holder as a
  hand-back. [backend] [web]
- B38 — Returns aren't offered, and are refused (400), on unconfirmed
  entries, payments of a bill on Bills to pay, money put in, money given,
  handovers and refunds. [backend] [web]

### Corrections (group 7)

- B39 — A member sends a correction of their own confirmed groceries, bill
  paid or payment in: new date, amount, items or description, purpose, a
  reason, and a new receipt when the amount changes. It waits for whoever
  confirms that kind (the holder for a payment in). Until it is confirmed
  the old values count, and Expenses shows "Correction pending · ৳430".
  [backend] [web]
- B40 — Once a correction is confirmed the new values count everywhere and
  the history shows both. A rejected or withdrawn correction leaves the
  entry as it was, and the sender sees the reason. [backend] [web]
- B41 — A member's correction keeps who it is for, the fund, the holder and
  the shared part. A new amount changes the pocket part and can't go below
  the shared part (400). [backend] [web]
- B42 — The owner or a manager changes any confirmed groceries, bill paid
  or payment in directly with a reason (**Edit**), the source and shared
  part included, with the spending cap checked again. It counts at once,
  and the member sees "Rabbi corrected your groceries ৳860 → ৳680" on Your
  entries. [backend] [web]
- B43 — Only one version of an entry ever counts, and only one correction
  of it waits at a time (409, and by the database). [backend]
- B44 — Lowering a confirmed payment in is refused when it would take the
  holder's cash below ৳0. [backend]
- B45 — A member can't correct someone else's entry (403), nor money given,
  a handover, a return or a refund (409). [backend]
- B46 — Expenses lists the current version of a corrected entry. The old
  version's page says "Corrected · see the current one ›", and the history
  lists every version. [backend] [web]

### Refunds (group 8)

- B47 — The owner or a manager records a refund to a member on Record a
  payment (amount, method, receipt) from the home fund cash they hold. It
  can't be more than they hold nor more than free to spend. It waits for
  the member, shown as "Waiting for Hijam", and stays locked in the payer's
  cash. [backend] [web]
- B48 — The member confirms on Home's Needs you that they got the refund,
  and only then does it count. "Not received" with a reason sends it back,
  and nothing counts. The payer can withdraw it while it waits.
  [backend] [web]
- B49 — A refund to yourself or to a member who has left is refused (400);
  a member or fund keeper recording one is refused (403). [backend]

### Across the phase

- B50 — Every endpoint answers another home's bills, entries, funds,
  contacts and members with 404 and never shows them. A cap, a bill
  payment, a return, a correction and a refund never reach across homes.
  [backend]
- B51 — Every new kind, bill change, resend, return, correction and refund
  is kept in history (`change_log`) and shown on its page; nothing is
  erased. [backend] [web]

## Automated checks

| Check                     | Command                                                                                               | Pass criteria                                                                                                                                     |
| ------------------------- | ----------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| Fast tests                | `make test-fast`                                                                                      | All pass; backend under 60 s, web under 90 s                                                                                                      |
| All tests with end-to-end | `docker compose up -d && make test`                                                                   | All pass, every earlier journey and `web/e2e/bills-and-payments.spec.ts`; none skipped                                                            |
| Lint                      | `make lint`                                                                                           | Ruff, pyright, ESLint, ember-template-lint, Stylelint, Glint clean                                                                                |
| Format                    | `make format-check`                                                                                   | Ruff format and Prettier report no changes                                                                                                        |
| No missing migration      | `make backend-migrations-check` (back up the dev database first)                                      | "No new upgrade operations detected"                                                                                                              |
| Migrations up and down    | `cd backend && uv run alembic downgrade base && uv run alembic upgrade head` on the test database     | Both succeed                                                                                                                                      |
| Phase 4 data migrates     | `alembic downgrade 5b1e8d3f6a72` (Phase 4's head), seed the homes above, `alembic upgrade head`       | Succeeds; every Phase 4 entry, item, fund and keeper unchanged; money put in has no purpose                                                       |
| Value sets match enums    | `test_every_check_matches_its_enum`                                                                   | Passes, with `EntryKind` (`bill`, `return`, `refund`), `EntryStatus.REPLACED`, `PaidFor`, `PaymentMethod`, `ReturnReason` and `ChangeEntity.BILL` |
| October 2026 replay       | `backend/tests/ledger/test_service.py` (B22) and `backend/tests/meals/test_service.py` (Phase 4's B5) | Rabbi's I paid is ৳11,410.00; the cost per meal and each member's meal cost still match                                                           |
| Contract and web types    | `make api-export api-types && git diff --exit-code api/ web/app/data/types/`                          | No diff                                                                                                                                           |
| Web build                 | `cd web && pnpm build`                                                                                | Succeeds                                                                                                                                          |
| Security review           | `/security-review` on the branch                                                                      | No open high or medium finding; each fixed or explained in the pull request                                                                       |
| CI                        | `CI OK` on the pull request                                                                           | Green                                                                                                                                             |

## TDD record

Every group's section in `tests.md` (groups 2–8) is complete: each selected
test is ✅, each unticked test has its reason, and no `xfail` or
`test.todo` mark is left. Every earlier test this phase changes (Phase 4's
403 for a member naming another buyer, the exact fields of `EntryOut`,
`FundOut` and `/home/summary`, and `GET /entries` listing every row) is
named in `tests.md` with what changed and why, and was approved at Gate 2.
Groups 1 and 9 have no behaviours of their own.

## Manual checks

1. **End-to-end walkthrough against the design.** As Rabbi (owner, Room A),
   with Hijam (manager, home fund keeper), Maruf (member) and Shusil
   (member):
   - Group 2: as Maruf, I paid (`WebIPaid.html`) → Rent ৳3,887.50 by bKash
     with a transaction ID to Hijam. As Hijam, confirm it on Needs you; the
     Funds page (`WebGroceryFund.html`) shows Hijam holding it in the home
     fund, "bKash · credited to Maruf"; Maruf's I paid grows. As Rabbi,
     Record a payment (`WebPayments.html`) for Shusil, received by me:
     saved at once.
   - Group 3: as Rabbi, Expenses → Bills: add Cook ৳2,500 not paid yet, due
     31 Oct; add Internet ৳1,050 paid on the spot by me. Bills to pay
     (`WebBillsToPay.html`) shows Cook with the cook's name and phone, an
     Estimated line for a bill with a default estimate, Landlord rent, the
     free-to-spend cash and Short by. As Hijam, Mark paid ৳1,000 of Cook:
     Part paid. Mark paid on the Landlord rent line asks the actual amount.
     Try to lower Cook below ৳1,000: refused. As Maruf, there is no Mark
     paid.
   - Group 4: as Rabbi, Give money → To pay a bill (`WebGiveMoney.html`)
     ৳1,500 to Maruf for the Cook. As Maruf, confirm it on Home, then I
     paid a bill (`WebPayBill.html`) ৳1,600: ৳1,500 given + ৳100 pocket. As
     Rabbi, confirm it: Cook shows Paid. As Maruf, report bulbs ৳300 paid on
     the spot (Household); the cost per meal doesn't change.
   - Group 5: as Hijam, reject Maruf's next payment ("Receipt not clear",
     `WebReject.html`). As Maruf, open it, Fix and send again with a new
     receipt; it waits again and the history shows the rejection. As
     Shusil, add groceries bought by Maruf; Maruf's Your entries shows it.
   - Group 6: as Hijam, on wire ৳800 (৳300 money given + ৳500 pocket), Return
     or exchange (`WebReturn.html`): returned ৳800, took a plug ৳350 with
     its receipt. As Rabbi, confirm: the entry shows "Returned ৳450", counts
     ৳350; Hijam's pocket part is ৳50 and nothing comes back to the fund.
     Try to return more than is left: refused.
   - Group 7: as Maruf, on his confirmed groceries ৳340 (`WebEntryHistory.html`),
     Send correction ৳430 with a new receipt: Expenses shows "Correction
     pending · ৳430" and ৳340 still counts. As Rabbi, confirm it: ৳430
     counts; the old link says "Corrected". As Rabbi, Edit Maruf's ৳860 to
     ৳680: Maruf's Your entries says so.
   - Group 8: as Rabbi, Record a payment → Refund ৳2,000 to Hijam: "Waiting
     for Hijam", locked in my cash. As Hijam, answer Not received; then a
     second refund, confirmed: my cash drops by ৳2,000.
   - Enter Rabbi's October 2026 groceries, internet bill and rent: Home's I
     paid reads ৳11,410.00.
2. **Responsive:** I paid (each purpose), Record a payment, Expenses → Bills
   and Add a bill, Bills to pay, Give money → To pay a bill, I paid a bill,
   Return or exchange, the entry page (correction, returns, replaced) and
   Home's new rows, at **320 px / 768 px / 1280 px**, in light and dark:
   nothing overflows, tables scroll or stack on a phone, money stays
   right-aligned.
3. **Keyboard only:** report a payment with a receipt, add and mark paid a
   bill, give money for a bill, pay it, record a return, send and confirm a
   correction, record and confirm a refund; Escape closes each dialog and
   focus returns to its button.
4. **Polish:** Lighthouse accessibility 100 on I paid, Record a payment,
   Bills to pay, I paid a bill and Return or exchange; a screen reader reads
   each amount with its taka sign, status and tag (Estimated, From
   September, Correction pending); empty states (no bills this month,
   nothing to pay, no payments yet) read well.

## Done means

- Every automated check above passes and every manual check is done.
- `specs/data-model.md` (`bill` and the `entry` changes marked _built_ and
  matching the migrations), `specs/tech-stack.md` (**Decided in Phase 5**,
  known limitations), `README.md` if setup changed, `specs/roadmap.md`
  (Phase 5 complete), `colivo-design/requirements.md` (change lines where
  the build differs) and `CHANGELOG.md` are updated.
- `api/openapi.json` is current.
- No secrets, `.env` or database files are committed.
