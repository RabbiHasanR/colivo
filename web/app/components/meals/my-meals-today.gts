import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { concat, fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { service } from '@ember/service';
import { waitForPromise } from '@ember/test-waiters';
import type MealsService from '../../services/meals';
import type SessionService from '../../services/session';
import type { TodayMember, TodaySession } from '../../services/meals';
import { dayMonth, timeOfDay } from '../../utils/dates';
import {
  OWN_MOST,
  answerOf,
  firstName,
  mealCount,
  mealIn,
  inSentence,
  planDoneText,
  stepped,
} from '../../utils/meals';
import { refusalFrom } from '../../utils/refusal';
import Button from '../ui/button';
import Card from '../ui/card';
import FormError from '../ui/form-error';
import AskChangeDialog from './ask-change-dialog';
import AwayDialog from './away-dialog';
import MealStepper from './meal-stepper';
import PlanDaysDialog from './plan-days-dialog';

/** What a plan or an undo saved and skipped (B56, B63). */
type Planned = Awaited<ReturnType<MealsService['planMeals']>>;

/** How long after the last press the counts are saved: taps add up first. */
const SAVE_PAUSE_MS = 400;

function pause(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/** The pressed counts without one session's. */
function without(
  pressed: Record<string, string>,
  id: string,
): Record<string, string> {
  return Object.fromEntries(
    Object.entries(pressed).filter(([each]) => each !== id),
  );
}

/**
 * A session's name and when it closes (B34); once it is locked for me,
 * "· confirmed, locked" (B21) or, with nobody's confirmation, "· closed,
 * locked" (B36).
 */
function sessionLabel(session: TodaySession): string {
  const { name } = session;
  if (!session.locked)
    return `${name} · closes ${timeOfDay(session.closes_at)}`;
  return `${name} · ${session.confirmed_by ? 'confirmed' : 'closed'}, locked`;
}

/** Why a locked session is locked: confirmed (B21), or closed (B36). */
function whyLocked(session: TodaySession): string {
  const { name } = session;
  return session.confirmed_by
    ? `${name} was confirmed by ${firstName(session.confirmed_by)}, so only the owner or a manager can change it now.`
    : `${name} closed at ${timeOfDay(session.closes_at)}. Ask the owner or a manager to change it.`;
}

/** My count in a session is my default: nothing set for today (B44). */
function isDefault(me: TodayMember, session: TodaySession): boolean {
  return mealIn(me, session).is_default ?? false;
}

/** I said I'm eating in a session (B55). */
function isEating(me: TodayMember, session: TodaySession): boolean {
  return answerOf(mealIn(me, session)) === 'eating';
}

/** I said I'm not eating in a session (B56). */
function isNotEating(me: TodayMember, session: TodaySession): boolean {
  return answerOf(mealIn(me, session)) === 'not-eating';
}

/** Every one of `sessions` has my answer `test` (B64); false with none. */
function all(
  me: TodayMember,
  sessions: TodaySession[],
  test: (me: TodayMember, session: TodaySession) => boolean,
): boolean {
  return sessions.length > 0 && sessions.every((session) => test(me, session));
}

/**
 * ✓ Eating today and Not eating today show while a session is open, and
 * never while I'm away (B6).
 */
function answersToday(me: TodayMember, open: TodaySession[]): boolean {
  return open.length > 0 && !me.away_until;
}

/** Where my latest request about a session today is (B40, B41). */
const REQUEST_TEXT = {
  pending: 'Asked · waiting',
  approved: 'Approved',
  declined: 'Declined',
} as const;

function requestText(session: TodaySession): string | null {
  return session.my_request ? REQUEST_TEXT[session.my_request] : null;
}

/** I may ask (again): unless my last ask still waits (B40, B92). */
function canAsk(session: TodaySession): boolean {
  return session.my_request !== 'pending';
}

const ASK_FOR_GUESTS = 'Bringing a guest? Ask to change.';

/** A Home button's look: tinted while what it opens is set (B22, B23). */
const SET = 'border-primary bg-primary-tint text-primary';
const UNSET = 'border-line text-muted';

/** Plan days…, with my last planned day while I have one (B23). */
function planLabel(until: string | null): string {
  return until ? `Plan days · until ${dayMonth(until)}` : 'Plan days…';
}

/** I'm away…, with my last away day while I'm away today (B22). */
function awayLabel(me: TodayMember): string {
  return me.away_until
    ? `I'm away · until ${dayMonth(me.away_until)}`
    : "I'm away…";
}

/**
 * Why a session is locked, and which can still change, as the design
 * writes it (B21, B36); none while nothing is locked for me. While I'm
 * away I ask about every meal, so only the guest line is left (B6).
 */
function lockNote(sessions: TodaySession[], me: TodayMember): string | null {
  if (me.away_until) return ASK_FOR_GUESTS;
  const locked = sessions.filter((session) => session.locked);
  if (!locked.length) return null;
  const open = sessions.filter((session) => !session.locked);
  const still = open.length
    ? [
        `You can change ${open.map((session) => inSentence(session.name)).join(' and ')} until ${open.length > 1 ? 'they close or are' : 'it closes or is'} confirmed.`,
      ]
    : [];
  return [...locked.map(whyLocked), ...still, ASK_FOR_GUESTS].join(' ');
}

/**
 * My meals today on Home, from `meals.today` (colivo-design/web/WebMemberHome.html): − / +
 * for your own meals in each session, saved after a short pause (B2).
 */
export default class MyMealsToday extends Component {
  @service declare meals: MealsService;
  @service declare session: SessionService;

  /** Presses so far: only the last one's pause ends in a save. */
  presses = 0;
  /** Own counts pressed but not saved yet, by session id. */
  @tracked pressed: Record<string, string> = {};
  /** Guest counts pressed but not saved yet, by session id (B59). */
  @tracked pressedGuests: Record<string, string> = {};
  /** Why the last save was refused. */
  @tracked refusal: string | null = null;
  /** Plan days is open (B60). */
  @tracked planning = false;

  /** My last planned day after today, from today's meals (B23). */
  get plannedUntil(): string | null {
    return this.meals.today?.my_planned_until ?? null;
  }
  /** I'm away is open (B1). */
  @tracked away = false;
  /** The locked session I am asking to change, while its popup is open. */
  @tracked asking: TodaySession | null = null;

  /**
   * "✓ I'm eating" on an open session, saved at once (B55): the count shown
   * when above 0, else none, and the API fills my default. Pressed again,
   * it is Undo (B57).
   */
  @action async eat(me: TodayMember, session: TodaySession): Promise<void> {
    if (isEating(me, session)) return this.undo([session]);
    await this.send(() => this.eating(me, [session]));
  }

  /**
   * "✓ Eating today": every session still open that I'm not eating in yet,
   * in one plan; pressed again, Undo for every open session (B64).
   */
  @action async eatToday(me: TodayMember): Promise<void> {
    if (all(me, this.openSessions, isEating)) {
      return this.undo(this.openSessions);
    }
    const sessions = this.openSessions.filter((each) => !isEating(me, each));
    await this.send(() => this.eating(me, sessions));
  }

  /** I'm eating in `sessions`: each at the count shown if above 0, else none (B55). */
  eating(me: TodayMember, sessions: TodaySession[]): Promise<Planned> {
    return this.meals.planMeals({
      served_on: this.date,
      eating: true,
      sessions: sessions.map((session) => {
        const own = this.own(me, session);
        return mealCount(own) === '0'
          ? { meal_session_id: session.id }
          : { meal_session_id: session.id, own };
      }),
    });
  }

  /** "✗ Not eating" on an open session, saved at once (B56); pressed again, Undo (B57). */
  @action async notEat(me: TodayMember, session: TodaySession): Promise<void> {
    if (isNotEating(me, session)) return this.undo([session]);
    await this.send(() => this.notEating([session]));
  }

  /** Put my meals back to the default, clearing the mark, in one undo (B57, B63). */
  async undo(sessions: TodaySession[]): Promise<void> {
    await this.send(() =>
      this.meals.undoMeals({
        served_on: this.date,
        meal_session_ids: sessions.map((session) => session.id),
      }),
    );
  }

  /**
   * "Not eating today": every session still open that I'm not already out
   * of, in one plan; pressed again, Undo for every open session (B56, B64).
   */
  @action async notEatToday(me: TodayMember): Promise<void> {
    if (all(me, this.openSessions, isNotEating)) {
      return this.undo(this.openSessions);
    }
    const sessions = this.openSessions.filter((each) => !isNotEating(me, each));
    await this.send(() => this.notEating(sessions));
  }

  notEating(sessions: TodaySession[]): Promise<Planned> {
    return this.meals.planMeals({
      served_on: this.date,
      eating: false,
      sessions: sessions.map((session) => ({ meal_session_id: session.id })),
    });
  }

  /** The sessions I can still change today. */
  get openSessions(): TodaySession[] {
    return this.sessions.filter((session) => !session.locked);
  }

  /**
   * Send a plan or an undo; a refusal shows the API's message, and meals it
   * skipped show why (B64).
   */
  async send(change: () => Promise<Planned>): Promise<void> {
    this.refusal = null;
    try {
      const { saved, skipped } = await change();
      if (skipped.length) {
        this.refusal = planDoneText(saved, skipped, this.sessions);
      }
    } catch (error) {
      const refusal = refusalFrom(error);
      if (!refusal) throw error;
      this.refusal = refusal.message;
    }
  }

  @action plan(open: boolean): void {
    this.planning = open;
  }

  @action goAway(open: boolean): void {
    this.away = open;
  }

  @action ask(session: TodaySession | null): void {
    this.asking = session;
  }

  /** My row in today's meals; none when I don't live here today (B7). */
  get me(): TodayMember | undefined {
    const today = this.meals.today;
    return today?.members.find(
      (each) => each.membership_id === today.my_membership_id,
    );
  }

  get date(): string {
    return this.meals.today?.date ?? '';
  }

  get lastDay(): string {
    return this.meals.today?.last_day ?? '';
  }

  get sessions(): TodaySession[] {
    return this.meals.today?.sessions ?? [];
  }

  own = (me: TodayMember, session: TodaySession): string =>
    this.pressed[session.id] ?? mealIn(me, session).own;

  guests = (me: TodayMember, session: TodaySession): string =>
    this.pressedGuests[session.id] ?? mealIn(me, session).guests;

  @action async step(
    me: TodayMember,
    session: TodaySession,
    by: 1 | -1,
  ): Promise<void> {
    const own = stepped(this.own(me, session), by, OWN_MOST);
    this.pressed = { ...this.pressed, [session.id]: own };
    await this.later(me);
  }

  /** Guests − / +, in half steps, saved with my own meals (B59). */
  @action async stepGuests(
    me: TodayMember,
    session: TodaySession,
    by: 1 | -1,
  ): Promise<void> {
    const guests = stepped(this.guests(me, session), by, Infinity);
    this.pressedGuests = { ...this.pressedGuests, [session.id]: guests };
    await this.later(me);
  }

  /** Save after a short pause, once the last press's pause has ended. */
  async later(me: TodayMember): Promise<void> {
    this.refusal = null;
    this.presses += 1;
    const press = this.presses;
    // Tests wait for the pause, as they wait for a request.
    await waitForPromise(pause(SAVE_PAUSE_MS));
    if (press === this.presses) await this.saveAll(me);
  }

  /**
   * Save each session pressed, once, with both its last counts; one that
   * ends where it was saved sends nothing.
   */
  async saveAll(me: TodayMember): Promise<void> {
    for (const session of this.sessions) {
      const pressedOwn = this.pressed[session.id];
      const pressedGuests = this.pressedGuests[session.id];
      if (pressedOwn === undefined && pressedGuests === undefined) continue;
      const saved = mealIn(me, session);
      const own = pressedOwn ?? saved.own;
      const guests = pressedGuests ?? saved.guests;
      if (
        mealCount(own) !== mealCount(saved.own) ||
        mealCount(guests) !== mealCount(saved.guests)
      ) {
        try {
          await this.meals.saveMeals({
            membership_id: me.membership_id,
            meal_session_id: session.id,
            served_on: this.date,
            own,
            guests,
          });
        } catch (error) {
          const refusal = refusalFrom(error);
          if (!refusal) throw error;
          this.refusal = refusal.message;
        }
      }
      // Saved, or put back: a press made meanwhile stays to be saved.
      if (this.pressed[session.id] === pressedOwn) {
        this.pressed = without(this.pressed, session.id);
      }
      if (this.pressedGuests[session.id] === pressedGuests) {
        this.pressedGuests = without(this.pressedGuests, session.id);
      }
    }
  }

  <template>
    {{#if this.me}}
      {{#let this.me as |me|}}
        <Card
          class="flex flex-wrap items-center justify-between gap-3 px-4 py-3.5"
          data-test-my-meals
        >
          <span class="text-[15px] font-semibold">My meals today ·
            {{dayMonth this.date}}</span>
          {{#if me.away_until}}
            <p
              class="basis-full text-sm leading-normal text-muted"
              data-test-my-away
            >You're away until
              {{dayMonth me.away_until}}. Shorten your away days first.</p>
            {{! Away, every meal is asked about, open ones too (B6). }}
            <div class="flex w-full flex-col gap-2">
              {{#each this.sessions as |session|}}
                <span class="flex flex-wrap items-center gap-x-3">
                  <span
                    class="text-xs text-muted sm:w-36"
                    data-test-my-session={{session.id}}
                  >{{sessionLabel session}}</span>
                  {{#let (requestText session) as |text|}}
                    {{#if text}}
                      <span
                        class="text-xs text-muted"
                        data-test-my-request={{session.id}}
                      >{{text}}</span>
                    {{/if}}
                  {{/let}}
                  {{#if (canAsk session)}}
                    <Button
                      @variant="link"
                      data-test-ask-change={{session.id}}
                      {{on "click" (fn this.ask session)}}
                    >Ask to change</Button>
                  {{/if}}
                </span>
              {{/each}}
            </div>
          {{else}}
            <div class="flex w-full flex-col gap-4 sm:gap-2">
              {{#each this.sessions as |session|}}
                {{! On a phone the name sits above; each group wraps whole. }}
                <span class="flex flex-wrap items-center gap-x-3 gap-y-2">
                  <span
                    class="flex basis-full gap-1 text-xs text-muted sm:basis-auto"
                  >
                    <span
                      class="sm:w-36"
                      data-test-my-session={{session.id}}
                    >{{sessionLabel session}}</span>
                    {{! A fixed slot on wide screens, so the rows line up. }}
                    <span class="sm:w-14">
                      {{#if (isDefault me session)}}
                        <span data-test-my-default={{session.id}}>· default</span>
                      {{/if}}
                    </span>
                  </span>
                  <span class="flex items-center gap-2">
                    <span class="text-xs text-muted">Own</span>
                    <MealStepper
                      @name={{session.name}}
                      @key={{session.id}}
                      @value={{this.own me session}}
                      @onLess={{fn this.step me session -1}}
                      @onMore={{fn this.step me session 1}}
                      @disabled={{session.locked}}
                    />
                  </span>
                  {{#unless session.locked}}
                    <span class="flex items-center gap-2">
                      <span class="text-xs text-muted">Guests</span>
                      <MealStepper
                        @name={{concat session.name " guests"}}
                        @key={{concat "guests:" session.id}}
                        @value={{this.guests me session}}
                        @onLess={{fn this.stepGuests me session -1}}
                        @onMore={{fn this.stepGuests me session 1}}
                      />
                    </span>
                    <span class="flex items-center gap-2">
                      {{#let (isEating me session) as |eating|}}
                        <button
                          type="button"
                          aria-pressed={{if eating "true" "false"}}
                          class="min-h-touch rounded-field border px-2.5 text-xs font-semibold
                            {{if
                              eating
                              'border-primary bg-primary-tint text-primary'
                              'border-line text-muted'
                            }}"
                          data-test-sure={{session.id}}
                          {{on "click" (fn this.eat me session)}}
                        >✓ I'm eating</button>
                      {{/let}}
                      {{#let (isNotEating me session) as |notEating|}}
                        <button
                          type="button"
                          aria-pressed={{if notEating "true" "false"}}
                          class="min-h-touch rounded-field border px-2.5 text-xs font-semibold
                            {{if
                              notEating
                              'border-ink-soft bg-divider text-ink'
                              'border-line text-muted'
                            }}"
                          data-test-not-eating={{session.id}}
                          {{on "click" (fn this.notEat me session)}}
                        >✗ Not eating</button>
                      {{/let}}
                    </span>
                  {{/unless}}
                  {{#if session.locked}}
                    {{#let (requestText session) as |text|}}
                      {{#if text}}
                        <span
                          class="text-xs text-muted"
                          data-test-my-request={{session.id}}
                        >{{text}}</span>
                      {{/if}}
                    {{/let}}
                    {{#if (canAsk session)}}
                      <Button
                        @variant="link"
                        data-test-ask-change={{session.id}}
                        {{on "click" (fn this.ask session)}}
                      >Ask to change</Button>
                    {{/if}}
                  {{/if}}
                </span>
              {{/each}}
            </div>
          {{/if}}
          <div class="flex basis-full flex-wrap gap-2">
            {{#if (answersToday me this.openSessions)}}
              {{#let (all me this.openSessions isEating) as |eating|}}
                <button
                  type="button"
                  aria-pressed={{if eating "true" "false"}}
                  class="min-h-touch rounded-field border px-2.5 text-xs font-semibold
                    {{if
                      eating
                      'border-primary bg-primary-tint text-primary'
                      'border-line text-muted'
                    }}"
                  data-test-eating-today
                  {{on "click" (fn this.eatToday me)}}
                >✓ Eating today</button>
              {{/let}}
              {{#let (all me this.openSessions isNotEating) as |notEating|}}
                <button
                  type="button"
                  aria-pressed={{if notEating "true" "false"}}
                  class="min-h-touch rounded-field border px-2.5 text-xs font-semibold
                    {{if
                      notEating
                      'border-ink-soft bg-divider text-ink'
                      'border-line text-muted'
                    }}"
                  data-test-not-eating-today
                  {{on "click" (fn this.notEatToday me)}}
                >Not eating today</button>
              {{/let}}
            {{/if}}
            <button
              type="button"
              class="min-h-touch rounded-field border px-2.5 text-xs font-semibold
                {{if this.plannedUntil SET UNSET}}"
              data-test-plan-days
              {{on "click" (fn this.plan true)}}
            >{{planLabel this.plannedUntil}}</button>
            <button
              type="button"
              class="min-h-touch rounded-field border px-2.5 text-xs font-semibold
                {{if me.away_until SET UNSET}}"
              data-test-away-days
              {{on "click" (fn this.goAway true)}}
            >{{awayLabel me}}</button>
          </div>
          {{#let (lockNote this.sessions me) as |note|}}
            {{#if note}}
              <p
                class="basis-full text-xs leading-normal text-muted"
                data-test-my-meals-note
              >{{note}}</p>
            {{/if}}
          {{/let}}
          {{#if this.refusal}}
            <FormError
              class="basis-full"
              data-test-meals-refusal
            >{{this.refusal}}</FormError>
          {{/if}}
        </Card>
        {{#if this.planning}}
          <PlanDaysDialog
            @sessions={{this.sessions}}
            @today={{this.date}}
            @lastDay={{this.lastDay}}
            @canManage={{this.session.isOwnerOrManager}}
            @members={{this.meals.today.members}}
            @onClose={{fn this.plan false}}
          />
        {{/if}}
        {{#if this.away}}
          <AwayDialog
            @today={{this.date}}
            @sessions={{this.sessions}}
            @onClose={{fn this.goAway false}}
          />
        {{/if}}
        {{#if this.asking}}
          {{#let (mealIn me this.asking) as |meals|}}
            <AskChangeDialog
              @session={{this.asking}}
              @day={{this.date}}
              @own={{meals.own}}
              @guests={{meals.guests}}
              @onClose={{fn this.ask null}}
            />
          {{/let}}
        {{/if}}
      {{/let}}
    {{/if}}
  </template>
}
