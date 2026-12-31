import { withDefaults } from '@warp-drive/core/reactive';
import type { components } from './types/api.generated';

type Schemas = components['schemas'];

/**
 * A record type for the cache (group 10): every field the API sends, kept
 * as it comes (lists and objects inside a record stay plain data). Listing
 * the fields as an object lets TypeScript catch one the API adds.
 */
function resource<T>(
  type: string,
  fields: Record<Exclude<keyof T, 'id'>, true>,
) {
  return withDefaults({
    type,
    fields: Object.keys(fields).map((name) => ({
      kind: 'field' as const,
      name,
    })),
  });
}

/** The record types the web keeps; `type` is what builders name. */
export const schemas = [
  resource<Schemas['RoomOut']>('room', {
    name: true,
    rent: true,
    beds: true,
    people: true,
    coming: true,
    each_pays: true,
    photos: true,
  }),
  resource<Schemas['MemberOut']>('member', {
    name: true,
    phone: true,
    email: true,
    role: true,
    status: true,
    joined_on: true,
    room: true,
    coming_room: true,
    move_from: true,
    shares_rent: true,
    contact_editable: true,
    id_document_type: true,
    photo_url: true,
    away_until: true,
    // The money they still hold of the funds (Phase 4, group 6).
    still_holds: true,
  }),
  // Owners and managers get everything; members the public fields.
  resource<Schemas['StayOut']>('stay', { starts_on: true, ends_on: true }),
  resource<Schemas['ContactOut'] & Schemas['ContactPublicOut']>('contact', {
    kind: true,
    name: true,
    account_ref: true,
    note: true,
    started_on: true,
    ended_on: true,
    methods: true,
    phones: true,
    bills: true,
    photo_url: true,
    documents: true,
  }),
  resource<Schemas['BillCategoryOut']>('bill-category', {
    name: true,
    bill_class: true,
    // Household or Landlord rent, whatever it is called now (group 10).
    starting: true,
    split: true,
    default_estimate: true,
    paid_to: true,
    removable: true,
  }),
  // A bill the home owes (Phase 5, group 3); on its page with its payments
  // and history.
  resource<Schemas['BillPageOut']>('bill', {
    // What it shows by: a one-off bill by its own name (group 10).
    name: true,
    bill_category: true,
    month: true,
    amount: true,
    due_on: true,
    note: true,
    paid_to: true,
    paid: true,
    waiting: true,
    left: true,
    status: true,
    created_by: true,
    removed_at: true,
    can_edit: true,
    payments: true,
    history: true,
  }),
  // Owners and managers get everything; members the public fields.
  resource<Schemas['HomeDetailsOut'] & Schemas['HomeDetailsPublicOut']>(
    'home',
    {
      name: true,
      code: true,
      address: true,
      lease_started_on: true,
      rent: true,
      rooms_total: true,
      rent_gap: true,
      rents: true,
      rent_change_months: true,
      landlord: true,
      landlord_name: true,
      photos: true,
      photos_max: true,
    },
  ),
  resource<Schemas['HomeRulesOut']>('home-rules', {
    deposit_months: true,
    notice_months: true,
    rent_basis: true,
    rent_split: true,
    rent_gap_policy: true,
    starts_on: true,
    rent_basis_change: true,
  }),
  resource<Schemas['SetupOut']>('setup', { steps: true }),
  resource<Schemas['TodaysMealsOut']>('todays-meals', {
    date: true,
    last_day: true,
    sessions: true,
    cook_for_total: true,
    home_guests_total: true,
    members: true,
    my_membership_id: true,
    away: true,
    my_planned_until: true,
  }),
  // One record per month, named by its month (`2026-11-01`).
  resource<Schemas['MealSessionOut']>('meal-session', {
    name: true,
    is_on: true,
    weight: true,
    closes_at: true,
  }),
  // A run of days a member answered the same way (B65, B83), named
  // `<membership id>:2026-11-27:not-eating`.
  resource<Schemas['PlannedOut']>('meal-plan', {
    membership_id: true,
    served_on: true,
    until: true,
    eating: true,
    sessions: true,
  }),
  // A member's away days (Phase 3c, B1).
  resource<Schemas['AwayOut']>('away-day', {
    membership_id: true,
    first_day: true,
    last_day: true,
    note: true,
    status: true,
    added_by: true,
  }),
  resource<Schemas['MealDefaultsOut']>('meal-defaults', {
    uses_home_default: true,
    sessions: true,
  }),
  resource<Schemas['ChangeRequestOut']>('meal-change-request', {
    membership_id: true,
    name: true,
    meal_session_id: true,
    session_name: true,
    served_on: true,
    own: true,
    guests: true,
    was_own: true,
    was_guests: true,
    status: true,
    requested_at: true,
  }),
  resource<Schemas['MealMonthOut']>('meal-month', {
    month: true,
    months: true,
    today: true,
    sessions: true,
    members: true,
    entries: true,
    day_totals: true,
    column_totals: true,
    total: true,
    days: true,
    home_guests_total: true,
    billable_meals: true,
    groceries: true,
    cost_per_meal: true,
    cost_total: true,
  }),
  // Money recorded in the home (Phase 4): groceries in group 2, money put in
  // and spending from a fund in group 4, gives and handovers in groups 5–6.
  resource<Schemas['SavedEntryOut']>('entry', {
    kind: true,
    occurred_on: true,
    amount: true,
    pocket_part: true,
    shared_part: true,
    shared_from: true,
    fund: true,
    // A handover's other fund (group 6).
    to_fund: true,
    member: true,
    holder: true,
    note: true,
    // Or its priced items, in order (group 8).
    lines: true,
    receipt_id: true,
    status: true,
    created_by: true,
    created_by_role: true,
    created_at: true,
    updated_at: true,
    decided_by: true,
    decided_at: true,
    reject_reason: true,
    reject_note: true,
    // A payment into a fund: what for, how, its transaction ID (Phase 5).
    paid_for: true,
    method: true,
    transaction_ref: true,
    // A bill paid: which bill, the owed bill it pays and whom (Phase 5).
    bill_category: true,
    // What a bill shows by, paid or given for (Phase 5, group 10).
    bill_name: true,
    bill: true,
    paid_to: true,
    // A return: its entry, what went back, what was taken and why; on
    // groceries and bills paid, the money back of their returns (Phase 5).
    original_id: true,
    original_kind: true,
    returned: true,
    taken: true,
    taken_receipt_id: true,
    return_reason: true,
    money_back: true,
    waiting_for: true,
    can_confirm: true,
    can_withdraw: true,
    // Every part of an expense paid by several people (Phase 5, group 25).
    split: true,
    // What its month spent, in the answer of a save that changed it (Phase 5,
    // group 10), and what it still has to pay, after a bill paid (group 15).
    spent: true,
    to_pay: true,
    // Why it was deleted, what the viewer may do, its history and what its
    // buyer can spend on it, on its page (group 9).
    delete_reason: true,
    delete_note: true,
    can_edit: true,
    can_delete: true,
    history: true,
    spendable: true,
    // Why nothing about it can change (Phase 5, group 23).
    cant_change: true,
    // Its receipt's link and type, on its page (group 11).
    receipt_url: true,
    receipt_type: true,
    // The funds a save changed, and what its month came to in them, in its
    // answer only (group 14; Phase 5, group 19).
    funds: true,
    totals: true,
    // On its page: its returns, what is left to give back and of its pocket
    // part, and whether the viewer may record a return (Phase 5).
    returns: true,
    left_to_return: true,
    pocket_left: true,
    can_return: true,
    can_correct: true,
    pending_correction: true,
    previous_amount: true,
    replaced_by: true,
  }),
  // Who paid something in a month, for Expenses' filter (Phase 5, group 14).
  resource<Schemas['MemberRef']>('payer', { name: true }),
  // Who can pay, and what each can spend, for Add expense (group 15).
  resource<Schemas['MemberSpendableOut']>('spendable', {
    name: true,
    cash: true,
  }),
  // Whom an expense can be paid to and our bills, for its form (group 18): the
  // only one of its type.
  resource<Schemas['ChoicesOut']>('choices', { payees: true, bills: true }),
  // What is left to pay in a month (Phase 5), kept since its group 15.
  resource<Schemas['BillsToPayOut']>('bills-to-pay', {
    month: true,
    months: true,
    lines: true,
    earlier: true,
    total: true,
    free_to_spend: true,
    short_by: true,
    can_pay: true,
  }),
  // A fund, its keepers (group 3), who has its cash now (groups 4 and 5) and
  // what waits (Phase 5, group 19).
  resource<Schemas['FundOut']>('fund', {
    kind: true,
    name: true,
    keepers: true,
    total: true,
    with_shoppers_total: true,
    holders: true,
    running_low: true,
    with_shoppers: true,
    waiting: true,
  }),
  // A row of the grocery fund's in and out this month, on a keeper's Home
  // (Phase 5, group 19).
  resource<Schemas['InOutRowOut']>('in-out', {
    occurred_on: true,
    kind: true,
    what: true,
    who: true,
    amount: true,
    left: true,
  }),
];
