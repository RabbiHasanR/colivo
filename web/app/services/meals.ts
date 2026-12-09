import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import {
  addMealSession,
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
import type Store from './store';

// For components, which don't import the data layer.
export type {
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
  const { sure, is_default } = saved;
  const inColumn = (each: { membership_id: string; meal_session_id: string }) =>
    each.membership_id === membership_id &&
    each.meal_session_id === meal_session_id;
  return {
    entries: [
      ...grid.entries.filter(
        (each) => !(inColumn(each) && each.served_on === served_on),
      ),
      {
        membership_id,
        meal_session_id,
        served_on,
        own,
        guests,
        // Its member's mark (B58); after an undo, the default again (B57).
        sure,
        is_default,
      },
    ],
    day_totals: grid.day_totals.map((day) =>
      day.served_on === served_on ? { ...day, total: saved.day_total } : day,
    ),
    column_totals: grid.column_totals.map((column) =>
      inColumn(column) ? { ...column, total: saved.column_total } : column,
    ),
    total: saved.month_total,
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
  @service declare store: Store;

  /**
   * Today's meals as Home shows them: a plain copy of the cached record, so
   * emptying the cache (switching home) never takes them off the page.
   */
  @tracked today: TodaysMeals | null = null;

  /** The month the meal grid shows: a plain copy, as with `today`. */
  @tracked month: MealMonth | null = null;
  /** The month asked for when the grid was last read; none is this month. */
  private monthAsked?: string;

  /** Open change requests, for the owner and managers on Meals (B41). */
  @tracked requests: ChangeRequest[] = [];

  /** Read today's meals (from the cache while fresh) for Home to show. */
  async readToday(): Promise<void> {
    await this.store.request(getTodaysMeals());
    this.today = this.store.plain<TodaysMeals>('todays-meals', 'todays-meals');
  }

  /** Read a month's meal grid (from the cache while fresh), this month's with none given. */
  async readMonth(month?: string): Promise<void> {
    this.monthAsked = month;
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
   * Set my own meals, eating or not (B55, B56). Home shows the answer's
   * change of today at once; the grids of its months are read again when
   * next shown, as a plan can change many of their cells (B62).
   */
  async planMeals(
    fields: MealPlanFields,
  ): Promise<Pick<MealPlan, 'saved' | 'skipped'>> {
    const { content } = await this.store.request<MealPlan>(planMeals(fields));
    return await this.showPlanned(fields, content);
  }

  /** Put my meals back to the default (B57, B63), shown as a plan is. */
  async undoMeals(
    fields: MealUndoFields,
  ): Promise<Pick<MealPlan, 'saved' | 'skipped'>> {
    const { content } = await this.store.request<MealPlan>(undoMeals(fields));
    return await this.showPlanned(fields, content);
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
   * today, with nothing read again.
   */
  async confirmMeals(fields: ConfirmFields): Promise<void> {
    const { content } = await this.store.request<Confirmed>(
      confirmMeals(fields),
    );
    this.showConfirmed(fields.served_on, content);
  }

  /**
   * Undo a session's confirmation on a date (B38). The grid and Home show
   * it waiting at once, and the billable meals without it.
   */
  async undoConfirm(fields: UndoFields): Promise<void> {
    const { content } = await this.store.request<Confirmed>(
      undoConfirm(fields),
    );
    this.showConfirmed(fields.served_on, content);
  }

  /**
   * Ask to change one's own meals after the lock (B40). Home shows the
   * session's request as waiting at once, with nothing read again.
   */
  async askChange(fields: ChangeRequestFields): Promise<void> {
    const { content } = await this.store.request<ChangeRequest>(
      askChange(fields),
    );
    if (!this.today || this.today.date !== content.served_on) return;
    this.showToday({
      sessions: this.today.sessions.map((session) =>
        session.id === content.meal_session_id
          ? { ...session, my_request: content.status }
          : session,
      ),
    });
  }

  /** Read the open change requests (from the cache while fresh) for Meals. */
  async readRequests(): Promise<void> {
    const { content } =
      await this.store.request<Doc<ChangeRequest[]>>(getChangeRequests());
    this.requests = content.data;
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
   * A plan's or an undo's answer on the page (B62, B80): each changed
   * member's today on Home and in the cache, and the grids of its months
   * stale, the one on screen read again at once (the answer has today
   * only); what it saved and skipped.
   */
  private async showPlanned(
    fields: { served_on: string; until?: string | null },
    answer: MealPlan,
  ): Promise<Pick<MealPlan, 'saved' | 'skipped'>> {
    if (this.today && answer.today) {
      const { sessions, cook_for_total, members } = withChange(
        this.today,
        answer.today,
      );
      this.showToday({ sessions, cook_for_total, members });
    }
    const until = fields.until ?? fields.served_on;
    this.gridsStale(fields.served_on, until);
    this.store.markStale('meal-plan');
    const shown = this.month?.month;
    if (shown && [monthOf(fields.served_on), monthOf(until)].includes(shown)) {
      await this.readMonth(this.monthAsked);
    }
    return { saved: answer.saved, skipped: answer.skipped };
  }

  /**
   * The grids of the months from `from` to `until` are read again when next
   * shown (B62); this month's under both its reads. A plan reaches the end
   * of next month at most, so these are `from`'s month and `until`'s.
   */
  private gridsStale(from: string, until: string): void {
    const thisMonth = this.today ? monthOf(this.today.date) : null;
    for (const month of new Set([monthOf(from), monthOf(until)])) {
      this.store.markRequestStale(getMealMonth(month));
      if (month === thisMonth) this.store.markRequestStale(getMealMonth());
    }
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
