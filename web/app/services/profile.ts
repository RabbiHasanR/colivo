import Service, { service } from '@ember/service';
import {
  getMyIdDocument,
  removeMyContact,
  requestMyContactCode,
  setMyContact,
  type ContactKind,
  type IdDocument,
  type MePerson,
} from '../data/builders/me';
import type { CodeSent } from '../data/builders/auth';
import type SessionService from './session';
import type Store from './store';

// For components, which don't import the data layer.
export type { CodeSent } from '../data/builders/auth';
export type { ContactKind, IdDocument } from '../data/builders/me';

/** Your own phone and email, changed on My profile (Phase 1c). */
export default class ProfileService extends Service {
  @service declare store: Store;
  @service declare session: SessionService;

  /** Your own ID document in this home, or null: "ID missing". */
  async myIdDocument(): Promise<IdDocument | null> {
    const { content } = await this.store.request<IdDocument | undefined>(
      getMyIdDocument(),
    );
    return content ?? null;
  }

  /** Send a code to your new phone or email. */
  async sendContactCode(contact: string): Promise<CodeSent> {
    const { content } = await this.store.request<CodeSent>(
      requestMyContactCode(contact),
    );
    return content;
  }

  /** Save your new phone or email with its code. */
  async setContact(contact: string, code: string): Promise<void> {
    const { content } = await this.store.request<MePerson>(
      setMyContact(contact, code),
    );
    this.showPerson(content);
  }

  /** Stop logging in with your phone or your email. */
  async removeContact(kind: ContactKind): Promise<void> {
    const { content } = await this.store.request<MePerson>(
      removeMyContact(kind),
    );
    this.showPerson(content);
  }

  /** The page, the shell and Members show the phone and email answered. */
  showPerson(person: MePerson): void {
    const me = this.session.me;
    if (me) this.session.me = { ...me, person };
    this.session.showOnMembers();
  }
}

declare module '@ember/service' {
  interface Registry {
    profile: ProfileService;
  }
}
