import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import {
  logIn,
  logOut,
  requestCode,
  signUp,
  type CodeSent,
  type LogInAnswer,
  type SignUpFields,
} from '../data/builders/auth';
import { getMe, setMyPhoto, updateMe, type Me } from '../data/builders/me';
import { ApiError, refusalReason } from '../utils/api-error';

// For components, which don't import the data layer.
export type { Me, Role } from '../data/builders/me';
import type RouterService from '@ember/routing/router-service';
import type Store from './store';
import type ContactsService from './contacts';
import type CurrentHomeService from './current-home';

/**
 * Who is logged in. The log-in itself is an httpOnly cookie the browser
 * keeps; this service only knows what `GET /me` and sign-up said.
 */
export default class SessionService extends Service {
  @service declare store: Store;
  @service declare router: RouterService;
  @service declare currentHome: CurrentHomeService;
  @service declare contacts: ContactsService;

  @tracked me: Me | null = null;

  /** Whether the logged-in person is the home's owner. */
  get isOwner(): boolean {
    return this.me?.membership.role === 'owner';
  }

  /** Whether the logged-in person runs the home: the owner or a manager. */
  get isOwnerOrManager(): boolean {
    const role = this.me?.membership.role;
    return role === 'owner' || role === 'manager';
  }

  /**
   * Who is logged in, in this tab's home: asks `GET /me` once, then
   * remembers. When there is nobody to show, says where to go instead:
   * `log-in` when nobody is logged in (401); `choose-home` when the tab
   * names no home of theirs and they have several (409 choose_home), or
   * names one they're no longer in (403 not_in_home), Phase 1b.
   */
  async landing(): Promise<Me | 'log-in' | 'choose-home'> {
    if (this.me) return this.me;
    try {
      const { content } = await this.store.request<Me>(getMe());
      this.me = content;
      return content;
    } catch (error) {
      if (error instanceof ApiError && error.kind === 'unauthorized') {
        return 'log-in';
      }
      if (refusalReason(error)) return 'choose-home';
      throw error;
    }
  }

  /**
   * Read who is logged in again (`GET /me`), for a page that must show what
   * the API has now: a phone or email can change elsewhere, on Members or in
   * another browser (Phase 1c). Errors go to the error handlers as usual.
   */
  async reloadMe(): Promise<Me> {
    const { content } = await this.store.request<Me>(getMe());
    this.me = content;
    return content;
  }

  /**
   * Open `homeId` in this tab, from "Choose a home" or the home switcher.
   * Who they are there is read first, so the tab goes straight to where
   * the guard would send them (the first log-in check, or Home): never a
   * page of the last home, and no second render that could swallow a
   * click. Nothing read in the last home may show in this one (B73).
   */
  async openHome(homeId: string): Promise<void> {
    this.currentHome.choose(homeId);
    this.currentHome.leftHomeName = null;
    this.me = null;
    const landing = await this.landing();
    const route = destination(landing);
    const alreadyThere = this.router.currentRouteName === route;
    await this.leaveTo(route);
    if (typeof landing === 'string') return;
    // What the guard does on entering the shell: the sidebar's card.
    void this.contacts.loadSummary().catch(() => undefined);
    // Already on that page (Home to Home): show the new home's.
    if (alreadyThere) await allowRedirect(this.router.refresh(route));
  }

  async requestCode(contact: string): Promise<CodeSent> {
    const { content } = await this.store.request<CodeSent>(
      requestCode(contact),
    );
    return content;
  }

  /** Create a home; this tab then acts in it, even for someone in others. */
  async signUp(fields: SignUpFields): Promise<Me> {
    const { content } = await this.store.request<Me>(signUp(fields));
    this.currentHome.choose(content.home.id);
    this.me = content;
    return content;
  }

  /** Fix your own name and finish the first log-in check (FR-86). */
  async updateMe(name: string): Promise<Me> {
    const { content } = await this.store.request<Me>(updateMe(name));
    this.me = content;
    return content;
  }

  /** Set your own profile photo (Phase 2); the app shows it at once. */
  async setMyPhoto(attachmentId: string): Promise<Me> {
    const { content } = await this.store.request<Me>(setMyPhoto(attachmentId));
    this.me = content;
    return content;
  }

  /**
   * Log in with a one-time code; the API sets the session cookie. A person
   * in one home acts in it at once; with several, they choose (Phase 1b).
   */
  async logIn(contact: string, code: string): Promise<LogInAnswer> {
    const { content } = await this.store.request<LogInAnswer>(
      logIn(contact, code),
    );
    if (content.me) {
      this.currentHome.choose(content.me.home.id);
      this.me = content.me;
    } else {
      // Several homes: they choose; never a home remembered from before.
      this.currentHome.forget();
    }
    return content;
  }

  /**
   * The session ended without a log-out here (a 401): forget who it was and
   * go to log-in. Nothing happens when nobody was logged in.
   */
  expire(): void {
    if (!this.me) return;
    this.me = null;
    void this.leaveTo('log-in');
  }

  /**
   * A request was refused (403). Removed from this tab's home while still in
   * others (`not_in_home`): go to "Choose a home", saying which home they
   * left (Phase 1b). Otherwise their role may have changed: check it.
   */
  async forbidden(error: ApiError): Promise<void> {
    if (refusalReason(error) === 'not_in_home') {
      this.leftHome();
      return;
    }
    await this.recheckRole();
  }

  /** This tab's home removed them: "Choose a home" says so. */
  leftHome(): void {
    if (!this.me) return;
    this.currentHome.leftHomeName = this.me.home.name;
    this.me = null;
    void this.leaveTo('choose-home');
  }

  /**
   * A request was refused (403): the owner may have changed this person's
   * role meanwhile. Ask `GET /me` again; if the role changed, re-run the
   * current page's access check, which sends them home from a page they may
   * no longer open (Members for a former manager).
   */
  async recheckRole(): Promise<void> {
    const before = this.me?.membership.role;
    if (!before) return;
    const { content } = await this.store.request<Me>(getMe());
    this.me = content;
    if (content.membership.role !== before) {
      // What they may see changed: nothing read before stays (B74).
      this.store.clearCache();
      this.router.refresh();
    }
  }

  /**
   * End the session in the API (it clears the cookie), forget who it was
   * and the home, and go to log-in: the next log-in starts from its own
   * answer, with nothing cached from this one (B74).
   */
  async logOut(): Promise<void> {
    await this.store.request(logOut());
    this.me = null;
    this.currentHome.forget();
    await this.leaveTo('log-in');
  }

  /**
   * Go to `route`, then empty the cache (B73, B74). Emptied once the page
   * is gone: a page still showing records can't lose them.
   */
  private async leaveTo(route: string): Promise<void> {
    await allowRedirect(this.router.transitionTo(route));
    this.store.clearCache();
  }
}

declare module '@ember/service' {
  interface Registry {
    session: SessionService;
  }
}

/** Wait for a transition; the guard redirecting it (the first log-in check) is fine. */
async function allowRedirect(transition: PromiseLike<unknown>): Promise<void> {
  try {
    await transition;
  } catch (error) {
    if (!(error instanceof Error && error.name === 'TransitionAborted')) {
      throw error;
    }
  }
}

/** Where opening a home lands: log-in, "Choose a home", the first log-in check, or Home. */
function destination(landing: Me | 'log-in' | 'choose-home'): string {
  if (typeof landing === 'string') return landing;
  return landing.membership.details_checked
    ? 'authenticated.index'
    : 'authenticated.welcome';
}
