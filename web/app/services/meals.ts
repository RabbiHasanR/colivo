import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import {
  addAwayDays,
  addMealSession,
  approveAwayDays,
  declineAwayDays,
  cancelAwayDays,
  changeAwayDays,
  getAwayDays,
  getAwayRequests,
  removeMealSession,
  askChange,
  confirmMeals,
  decideRequest,
  getChangeRequests,
  getMealDefaults,
  getMealMonth,
  getMealSessions,
  getPlannedMeals,
  getTodaysMeals,
  planMeals,
  saveHomeGuests,
  saveMealEntry,
  saveMealSessions,
  saveHomeDefaults,
  saveMyDefaults,
  undoConfirm,
  undoMeals,
  type AwayChanged,
  type AwayChangeFields,
  type AwayDay,
  type AwayFields,
  type ChangeRequest,
  type ChangeRequestFields,
  type ConfirmFields,
  type RequestDecided,
  type MealDayFields,
  type MealEntryFields,
  type MealDefaultFields,
  type MealDefaults,
  type MealPlan,
  type MealPlanFields,
  type MyDefaultsFields,
  type Confirmed,
  type MealMonth,
  type MealSession,
  type MealSessionFields,
  type NewMealSessionFields,
  type Planned,
  type SavedMealDay,
  type SavedMeals,
  type SessionDay,
  type TodayChange,
  type TodaysMeals,
  type MealUndoFields,
  type UndoFields,
} from '../data/builders/meals';
import type { Doc } from '../data/builders/request';
import { gridWithAway, todayWithAway } from '../utils/away';
import { addDays } from '../utils/dates';
import { monthEnd } from '../utils/months';

/** What a plan or an undo changed in a month's grid (B82). */
type MonthChange = NonNullable<MealPlan['month']>;
/** One cell of the grid. */
type Cell = MealMonth['entries'][number];
import type HomeSummaryService from './home-summary';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  AwayChanged,
  AwayChangeFields,
  AwayDay,
  AwayFields,
  ChangeRequest,
  MealPlanFields,
  Planned,
  Skipped,
  ChangeRequestFields,
  ConfirmFields,
  GridMember,
  GridSession,
  MealCount,
  MealDayFields,
  MealDefaults,
  MyDefaultsFields,
  MealEntryFields,
  MealMonth,
  MealSession,
  MealSessionFields,
  NewMealSessionFields,
  TodayMember,
  TodaySession,
  TodaysMeals,
} from '../data/builders/meals';

/** Today's meals with a saved entry in place: its counts and the totals. */
function withSaved(today: TodaysMeals, saved: SavedMeals): TodaysMeals {
  const { meal_session_id: sessionId, own, guests, sure, is_default } = saved;
  return {
    ...today,
    sessions: today.sessions.map((session) =>
      session.id === sessionId
        ? { ...session, cook_for: saved.cook_for }
        : session,
    ),
    cook_for_total: saved.cook_for_total,
    members: today.members.map((member) =>
      member.membership_id === saved.membership_id
        ? {
            ...member,
            total: saved.member_total,
            meals: member.meals.map((meal) =>
              meal.meal_session_id === sessionId
                ? // After an undo it is the default again (B57).
                  { ...meal, own, guests, sure, is_default }
                : meal,
            ),
          }
        : member,
    ),
  };
}

/**
 * Today's meals with a plan's or an undo's change in place (B62): my meals
 * in its sessions, my total, their Cook for and the day's.
 */
function withChange(today: TodaysMeals, change: TodayChange): TodaysMeals {
  const cookFor = new Map(change.sessions.map((each) => [each.id, each]));
  const changes = new Map(
    change.members.map((each) => [each.membership_id, each]),
  );
  return {
    ...today,
    sessions: today.sessions.map((session) => ({
      ...session,
      cook_for: cookFor.get(session.id)?.cook_for ?? session.cook_for,
    })),
    cook_for_total: change.cook_for_total,
    // Each member the plan changed: their meals and total (B62, B80).
    members: today.members.map((member) => {
      const changed = changes.get(member.membership_id);
      if (!changed) return member;
      const meals = new Map(
        changed.meals.map((meal) => [meal.meal_session_id, meal]),
      );
      return {
        ...member,
        total: changed.member_total,
        meals: member.meals.map(
          (meal) => meals.get(meal.meal_session_id) ?? meal,
        ),
      };
    }),
  };
}

/** The grid's fields with a saved entry in place: its cell and the totals. */
function gridWithSaved(grid: MealMonth, saved: SavedMeals) {
  const { membership_id, meal_session_id, served_on, own, guests } = saved;
  // Its member's mark (B58); after an undo, the default again (B57).
  const { sure, is_default } = saved;
  return gridWithChange(grid, {
    month: monthOf(served_on),
    cells: [
      {
        membership_id,
        meal_session_id,
        served_on,
        own,
        guests,
        sure,
        is_default,
      },
    ],
    day_totals: [{ served_on, total: saved.day_total }],
    column_totals: [
      { membership_id, meal_session_id, total: saved.column_total },
    ],
    total: saved.month_total,
  });
}

/**
 * The grid's fields with a change in place (B82): each changed cell, the
 * changed days' and columns' totals, and the month's total.
 */
function gridWithChange(grid: MealMonth, change: MonthChange) {
  const key = (each: Pick<Cell, 'membership_id' | 'meal_session_id'>) =>
    `${each.membership_id}:${each.meal_session_id}`;
  const cellKey = (each: Cell) => `${key(each)}:${each.served_on}`;
  const changed = new Set(change.cells.map(cellKey));
  const days = new Map(change.day_totals.map((d) => [d.served_on, d.total]));
  const columns = new Map(change.column_totals.map((c) => [key(c), c.total]));
  return {
    entries: [
      ...grid.entries.filter((each) => !changed.has(cellKey(each))),
      ...change.cells,
    ],
    day_totals: grid.day_totals.map((day) => ({
      ...day,
      total: days.get(day.served_on) ?? day.total,
    })),
    column_totals: grid.column_totals.map((column) => ({
      ...column,
      total: columns.get(key(column)) ?? column.total,
    })),
    total: change.total,
  };
}

/** The 1st of a date's month: `2026-11-21` is `2026-11-01`. */
function monthOf(day: string): string {
  return `${day.slice(0, 8)}01`;
}

/** The grid's session days with a saved one in place (B17, B19). */
function withDay(days: SessionDay[], saved: SessionDay): SessionDay[] {
  const { meal_session_id, served_on, home_guests } = saved;
  const { confirmed_by, confirmed_at, locked } = saved;
  return [
    ...days.filter(
      (each) =>
        !(
          each.meal_session_id === meal_session_id &&
          each.served_on === served_on
        ),
    ),
    {
      meal_session_id,
      served_on,
      home_guests,
      confirmed_by,
      confirmed_at,
      locked,
    },
  ];
}

/** A meal's keys: whose, which session, which date. */
interface MealKey {
  membership_id: string;
  meal_session_id: string;
  served_on: string;
}

/** Whether a confirm wrote this default as the member's meals (B48, B68). */
function wasWritten(confirmed: Confirmed, meal: MealKey): boolean {
  return confirmed.written.some(
    (each) =>
      each.membership_id === meal.membership_id &&
      each.meal_session_id === meal.meal_session_id &&
      each.served_on === meal.served_on,
  );
}

/**
 * The grid's fields after confirming: its days, the defaults written as
 * set (B68), and billable meals (B23).
 */
function gridConfirmed(grid: MealMonth, confirmed: Confirmed) {
  return {
    days: confirmed.days.reduce(withDay, grid.days),
    entries: grid.entries.map((entry) =>
      wasWritten(confirmed, entry) ? { ...entry, is_default: false } : entry,
    ),
    members: grid.members.map((member) => ({
      ...member,
      billable:
        confirmed.billable.find(
          (each) => each.membership_id === member.membership_id,
        )?.billable ?? '0',
    })),
    billable_meals: confirmed.billable_meals,
  };
}

/** Meals (Phase 3): today's meals on Home, and the meal grid. */
export default class MealsService extends Service {
  @service declare homeSummary: HomeSummaryService;
  @service declare store: Store;

  /**
   * Today's meals as Home shows them: a plain copy of the cached record, so
   * emptying the cache (switching home) never takes them off the page.
   */
  @tracked today: TodaysMeals | null = null;

  /** The month the meal grid shows: a plain copy, as with `today`. */
  @tracked month: MealMonth | null = null;

  /**
   * Open change requests on Meals: everyone's for the owner and managers
   * (B41), a member's own (B86). Plain copies, as with `today`: Home's
   * Needs you shows them too.
   */
  @tracked requests: ChangeRequest[] = [];

  /**
   * Members' away requests, for the owner and managers (B16). Plain copies,
   * as with `requests`.
   */
  @tracked awayRequests: AwayDay[] = [];

  /** Read today's meals (from the cache while fresh) for Home to show. */
  async readToday(): Promise<void> {
    await this.store.request(getTodaysMeals());
    this.today = this.store.plain<TodaysMeals>('todays-meals', 'todays-meals');
  }

  /** Read a month's meal grid (from the cache while fresh), this month's with none given. */
  async readMonth(month?: string): Promise<void> {
    const { content } = await this.store.request<Doc<{ id: string }>>(
      getMealMonth(month),
    );
    this.month = this.store.plain<MealMonth>('meal-month', content.data.id);
  }

  /**
   * Save one session's meals. Home and the cached record show the answer
   * at once, with nothing read again (B72), when the date is today: the
   * grid saves other days too (B12).
   */
  async saveMeals(fields: MealEntryFields): Promise<void> {
    const { content } = await this.store.request<SavedMeals>(
      saveMealEntry(fields),
    );
    this.showSaved(content);
    // A count of an answered meal is part of its planned run (B66).
    this.store.markStale('meal-plan');
    // My own later day may change my last planned day, which only today's
    // meals know (B23): read them again when next shown.
    const { today } = this;
    if (
      today &&
      fields.membership_id === today.my_membership_id &&
      fields.served_on > today.date
    ) {
      this.store.markStale('todays-meals');
    }
  }

  /**
   * Away days, latest first: mine for I'm away (B1), or a member's for
   * their page (B11). Read from the cache while fresh.
   */
  async readAway(membershipId?: string): Promise<AwayDay[]> {
    const { content } = await this.store.request<Doc<AwayDay[]>>(
      getAwayDays(membershipId),
    );
    return content.data;
  }

  /**
   * Add away days (B1, B2). Home shows the answer's meals and who is away,
   * with nothing read again (B4); the answer says what was left as it was.
   */
  async addAway(fields: AwayFields): Promise<AwayChanged> {
    const { content } = await this.store.request<AwayChanged>(
      addAwayDays(fields),
    );
    this.showAway(content);
    return content;
  }

  /** Change away days' dates or note (B5, B12), shown as an add is. */
  async changeAway(
    away: AwayDay,
    fields: AwayChangeFields,
  ): Promise<AwayChanged> {
    const { content } = await this.store.request<AwayChanged>(
      changeAwayDays(away.id, fields),
    );
    this.showAway(content, away);
    return content;
  }

  /** Cancel away days (B5); days already past stay. Shown as an add is. */
  async cancelAway(id: string): Promise<AwayChanged> {
    const { content } = await this.store.request<AwayChanged>(
      cancelAwayDays(id),
    );
    this.showAway(content);
    return content;
  }

  /** Read the away requests (always from the API) for the owner and managers (B16). */
  async readAwayRequests(): Promise<void> {
    const { content } =
      await this.store.request<Doc<AwayDay[]>>(getAwayRequests());
    this.awayRequests = this.store.plainList<AwayDay>('away-day', content.data);
  }

  /**
   * Approve an away request (B16): its meals show as an add's do, with
   * nothing read again, and it leaves the list.
   */
  async approveAway(id: string): Promise<void> {
    const { content } = await this.store.request<AwayChanged>(
      approveAwayDays(id),
    );
    this.showAway(content);
    this.awayRequests = this.awayRequests.filter((away) => away.id !== id);
  }

  /**
   * Decline an away request (B16): it leaves the list, and the member's
   * away days are read again when next shown.
   */
  async declineAway(id: string): Promise<void> {
    await this.store.request(declineAwayDays(id));
    this.store.markStale('away-day');
    this.awayRequests = this.awayRequests.filter((away) => away.id !== id);
  }

  /**
   * My planned days, for Plan days (B66): read from the cache while fresh,
   * and again after a plan, an undo or a save.
   */
  async readPlanned(): Promise<Planned[]> {
    const { content } =
      await this.store.request<Doc<Planned[]>>(getPlannedMeals());
    return content.data;
  }

  /**
   * Set meals, eating or not (B55, B56, B78). Home shows the answer's
   * change of today and the cached grid its month's change, with nothing
   * read again (B62, B82).
   */
  async planMeals(
    fields: MealPlanFields,
  ): Promise<Pick<MealPlan, 'saved' | 'skipped'>> {
    const { content } = await this.store.request<MealPlan>(planMeals(fields));
    return this.showPlanned(content);
  }

  /** Put my meals back to the default (B57, B63), shown as a plan is. */
  async undoMeals(
    fields: MealUndoFields,
  ): Promise<Pick<MealPlan, 'saved' | 'skipped'>> {
    const { content } = await this.store.request<MealPlan>(undoMeals(fields));
    return this.showPlanned(content);
  }

  /**
   * Set a day's home guests in one or more sessions, in one request (B17,
   * B72). The grid shows each answered day at once, and Home its Cook for
   * and home guests when the date is today; nothing is read again.
   */
  async saveHomeGuests(fields: MealDayFields): Promise<void> {
    const { content } = await this.store.request<SavedMealDay[]>(
      saveHomeGuests(fields),
    );
    const last = content.at(-1);
    if (!last) return;
    this.showInMonth(monthOf(fields.served_on), (grid) => ({
      days: content.reduce(withDay, grid.days),
      home_guests_total: last.home_guests_total,
    }));
    if (this.today?.date !== fields.served_on) return;
    this.showToday({
      sessions: this.today.sessions.map((session) => {
        const saved = content.find((day) => day.meal_session_id === session.id);
        return saved
          ? {
              ...session,
              cook_for: saved.cook_for,
              home_guests: saved.home_guests,
            }
          : session;
      }),
      cook_for_total: last.cook_for_total,
      home_guests_total: last.day_home_guests,
    });
  }

  /**
   * Confirm sessions of a date or a range (B19, B37). The grid shows the
   * answer's days and billable meals at once, and Home its sessions of
   * today; only Home's summary, if shown, is read again (B58).
   */
  async confirmMeals(fields: ConfirmFields): Promise<void> {
    const { content } = await this.store.request<Confirmed>(
      confirmMeals(fields),
    );
    this.showConfirmed(fields.served_on, content);
    await this.homeSummary.changed();
  }

  /**
   * Undo a session's confirmation on a date (B38). The grid and Home show
   * it waiting at once, and the billable meals without it; Home's summary,
   * if shown, is read again (B58).
   */
  async undoConfirm(fields: UndoFields): Promise<void> {
    const { content } = await this.store.request<Confirmed>(
      undoConfirm(fields),
    );
    this.showConfirmed(fields.served_on, content);
    await this.homeSummary.changed();
  }

  /**
   * Ask to change one's own meals after the lock (B40). Home and the grid
   * show the request as waiting at once, with nothing read again (B86).
   */
  async askChange(fields: ChangeRequestFields): Promise<void> {
    const { content } = await this.store.request<Doc<ChangeRequest>>(
      askChange(fields),
    );
    const asked = content.data;
    this.store.addToList(getChangeRequests(), 'meal-change-request', asked.id);
    this.requests = [...this.requests, asked];
    if (!this.today || this.today.date !== asked.served_on) return;
    this.showToday({
      sessions: this.today.sessions.map((session) =>
        session.id === asked.meal_session_id
          ? { ...session, my_request: asked.status }
          : session,
      ),
    });
  }

  /** Read the open change requests (from the cache while fresh) for Meals. */
  async readRequests(): Promise<void> {
    const { content } =
      await this.store.request<Doc<ChangeRequest[]>>(getChangeRequests());
    this.requests = this.store.plainList<ChangeRequest>(
      'meal-change-request',
      content.data,
    );
  }

  /**
   * Approve or decline a change request (B41). It leaves the list on the
   * page and in the cache, and an approved meal shows as a save does, with
   * nothing read again.
   */
  async decide(id: string, decision: 'approve' | 'decline'): Promise<void> {
    const { content } = await this.store.request<RequestDecided>(
      decideRequest(id, decision),
    );
    if (content.entry) this.showSaved(content.entry);
    this.store.removeFromList(getChangeRequests(), 'meal-change-request', id);
    this.requests = this.requests.filter((request) => request.id !== id);
  }

  /** Each session's default meals, for My profile (from the cache while fresh). */
  async readDefaults(): Promise<MealDefaults> {
    const { content } =
      await this.store.request<Doc<MealDefaults>>(getMealDefaults());
    return content.data;
  }

  /**
   * Set all my own default meals and whether the home's count (B44, B46).
   * The answer replaces the cached defaults; a default changes the counts
   * of today's meals and the grids, so they are read again when next shown
   * (B72).
   */
  async saveMyDefaults(fields: MyDefaultsFields): Promise<MealDefaults> {
    const { content } = await this.store.request<Doc<MealDefaults>>(
      saveMyDefaults(fields),
    );
    this.store.markStale('todays-meals');
    this.store.markStale('meal-month');
    return content.data;
  }

  /**
   * Set the home's default meals for everyone (B45), as saveMyDefaults: the
   * answer replaces the cached defaults, and today's meals and the grids
   * are read again when next shown.
   */
  async saveHomeDefaults(defaults: MealDefaultFields[]): Promise<MealDefaults> {
    const { content } = await this.store.request<Doc<MealDefaults>>(
      saveHomeDefaults(defaults),
    );
    this.store.markStale('todays-meals');
    this.store.markStale('meal-month');
    return content.data;
  }

  /** The home's meal sessions for Home rules (from the cache while fresh). */
  async readSessions(): Promise<MealSession[]> {
    const { content } =
      await this.store.request<Doc<MealSession[]>>(getMealSessions());
    return content.data;
  }

  /**
   * Turn the meal sessions on or off and set their weights (B26, B28). The
   * answer replaces the cached sessions; today's meals and the grids list
   * other sessions now, so they are read again when next shown (B72).
   */
  async saveSessions(sessions: MealSessionFields[]): Promise<MealSession[]> {
    const { content } = await this.store.request<Doc<MealSession[]>>(
      saveMealSessions(sessions),
    );
    this.store.markStale('todays-meals');
    this.store.markStale('meal-month');
    return content.data;
  }

  /**
   * Add a session (B50). The answer replaces the cached sessions; today's
   * meals, the grids and the defaults list it too, so they are read again
   * when next shown (B72).
   */
  async addSession(fields: NewMealSessionFields): Promise<MealSession[]> {
    const { content } = await this.store.request<Doc<MealSession[]>>(
      addMealSession(fields),
    );
    this.listsOfSessionsStale();
    return content.data;
  }

  /**
   * Remove a session from today (B53). As with adding, the answer replaces
   * the cached sessions and what lists them is read again (B72).
   */
  async removeSession(id: string): Promise<MealSession[]> {
    const { content } = await this.store.request<Doc<MealSession[]>>(
      removeMealSession(id),
    );
    this.listsOfSessionsStale();
    return content.data;
  }

  /**
   * A plan's or an undo's answer on the page, with nothing read again (B62,
   * B80, B82): each changed member's today on Home, and its month's change
   * in the cached grid; what it saved and skipped.
   */
  private showPlanned(answer: MealPlan): Pick<MealPlan, 'saved' | 'skipped'> {
    this.showChanges(answer);
    return { saved: answer.saved, skipped: answer.skipped };
  }

  /**
   * Away days' answer on the page, with nothing read again (B2, B4, B20):
   * its meals as a plan's, the grid's shading, and whether the member is
   * away today.
   */
  private showAway(answer: AwayChanged, before?: AwayDay): void {
    this.showChanges(answer);
    if (answer.month) {
      this.showInMonth(answer.month.month, (grid) =>
        gridWithAway(grid, answer.away),
      );
    }
    this.otherMonthsStale(answer, before);
    if (this.today) {
      const { date, last_day } = this.today;
      const memberId = answer.away.membership_id;
      this.showToday({
        members: this.today.members.map((member) =>
          member.membership_id === memberId
            ? { ...member, away_until: answer.away_until }
            : member,
        ),
        away: todayWithAway(this.today.away, answer.away, date, last_day),
      });
    }
    this.store.markStale('away-day');
  }

  /**
   * The grids of the months away days changed, as they are and as they
   * were, are read again when next shown, but for the answer's month: the
   * answer has that one month's grid (B12).
   */
  private otherMonthsStale(answer: AwayChanged, before?: AwayDay): void {
    const days = before ? [answer.away, before] : [answer.away];
    const firsts = days.map(({ first_day }) => first_day).sort();
    const lasts = days.map(({ last_day }) => last_day).sort();
    const last = monthOf(lasts[lasts.length - 1]!);
    for (
      let month = monthOf(firsts[0]!);
      month <= last;
      month = addDays(monthEnd(month), 1)
    ) {
      if (month !== answer.month?.month) {
        this.store.markRequestStale(getMealMonth(month));
      }
    }
  }

  /**
   * A change's meals on the page (B62, B82): today's on Home, and its
   * month's in the cached grid; planned runs are read again.
   */
  private showChanges(
    answer: Pick<MealPlan, 'today' | 'month' | 'my_planned_until'>,
  ): void {
    if (this.today && answer.today) {
      const { sessions, cook_for_total, members } = withChange(
        this.today,
        answer.today,
      );
      this.showToday({ sessions, cook_for_total, members });
    }
    // My last planned day, for Plan days… (B23).
    if (this.today) {
      this.showToday({ my_planned_until: answer.my_planned_until });
    }
    const change = answer.month;
    if (change) {
      this.showInMonth(change.month, (grid) => gridWithChange(grid, change));
    }
    this.store.markStale('meal-plan');
  }

  /** Today's meals, the grids and the defaults list every session. */
  private listsOfSessionsStale(): void {
    this.store.markStale('todays-meals');
    this.store.markStale('meal-month');
    this.store.markStale('meal-defaults');
  }

  /**
   * A confirm's or an undo's answer on the page, with nothing read again:
   * the grid's days and billable meals, and today's sessions it includes.
   */
  private showConfirmed(servedOn: string, confirmed: Confirmed): void {
    this.showInMonth(monthOf(servedOn), (grid) =>
      gridConfirmed(grid, confirmed),
    );
    if (!this.today) return;
    const today = this.today.date;
    if (!confirmed.days.some((day) => day.served_on === today)) return;
    this.showToday({
      sessions: this.today.sessions.map((session) => {
        const day = confirmed.days.find(
          (each) =>
            each.meal_session_id === session.id && each.served_on === today,
        );
        if (!day) return session;
        const { confirmed_by, confirmed_at, locked, can_undo } = day;
        return { ...session, confirmed_by, confirmed_at, locked, can_undo };
      }),
      members: this.today.members.map((member) => ({
        ...member,
        meals: member.meals.map((meal) =>
          wasWritten(confirmed, {
            ...meal,
            membership_id: member.membership_id,
            served_on: today,
          })
            ? { ...meal, is_default: false }
            : meal,
        ),
      })),
    });
  }

  /**
   * A saved meal on the page, with nothing read again (B72): in its month's
   * grid, and on Home when the date is today.
   */
  private showSaved(saved: SavedMeals): void {
    this.showInMonth(monthOf(saved.served_on), (grid) =>
      gridWithSaved(grid, saved),
    );
    if (this.today?.date !== saved.served_on) return;
    const { sessions, cook_for_total, members } = withSaved(this.today, saved);
    this.showToday({ sessions, cook_for_total, members });
  }

  /** Today's meals with `fields` changed, on Home and in the cache (B72). */
  private showToday(fields: Partial<TodaysMeals>): void {
    if (!this.today) return;
    this.today = { ...this.today, ...fields };
    this.store.updateIfRead('todays-meals', 'todays-meals', fields);
  }

  /**
   * A month's grid with `change` made, on the page and in the cache, if
   * that month was read (B12).
   */
  private showInMonth(
    month: string,
    change: (grid: MealMonth) => Partial<MealMonth>,
  ): void {
    const grid = this.store.plain<Partial<MealMonth>>('meal-month', month);
    if (!grid.entries) return;
    const fields = change(grid as MealMonth);
    this.store.updateIfRead('meal-month', month, fields);
    if (this.month?.month === month) this.month = { ...this.month, ...fields };
  }
}

declare module '@ember/service' {
  interface Registry {
    meals: MealsService;
  }
}
