import Service, { service } from '@ember/service';
import {
  addMember,
  changeRole,
  deactivateMember,
  listMembers,
  reactivateMember,
  removeMemberContact,
  requestMemberContactCode,
  getIdDocument,
  setIdDocument,
  setMemberPhoto,
  setMemberContact,
  setRentShare,
  updateMember,
  type ContactKind,
  type IdDocument,
  type IdDocumentFields,
  type Member,
  type MemberChanges,
  type MemberFields,
  type NewRole,
  type PublicMember,
} from '../data/builders/members';
import type { CodeSent } from '../data/builders/auth';
import type { Doc } from '../data/builders/request';
import type SessionService from './session';
import type Store from './store';

// For components, which don't import the data layer.
export type { CodeSent } from '../data/builders/auth';
export type {
  ContactKind,
  IdDocument,
  Member,
  MemberChanges,
  MemberFields,
  PublicMember,
} from '../data/builders/members';

/** The home's members: the owner and managers change them, members read. */
export default class MembersService extends Service {
  @service declare store: Store;
  @service declare session: SessionService;

  async list(): Promise<Member[]> {
    const { content } = await this.store.request<Doc<Member[]>>(listMembers());
    return content.data;
  }

  /** The current members, as another member sees them (B80). */
  async directory(): Promise<PublicMember[]> {
    const { content } =
      await this.store.request<Doc<PublicMember[]>>(listMembers());
    return content.data;
  }

  /** Before a member's photo shows: renew its link if it has ended (B130). */
  renewPhotoLinks(): Promise<void> {
    return this.store.renewIfOld(listMembers());
  }

  /** Add a member; they show in the cached list at once (B72). */
  async add(fields: MemberFields): Promise<Member> {
    const { content } = await this.store.request<Doc<Member>>(
      addMember(fields),
    );
    this.store.addToList(listMembers(), 'member', content.data.id);
    // Each share counts the members: the rooms table is read when next shown.
    this.store.markStale('room');
    return content.data;
  }

  async deactivate(id: string, on: string): Promise<Member> {
    const { content } = await this.store.request<Doc<Member>>(
      deactivateMember(id, on),
    );
    // Their room stay changed: the rooms table is read when next shown.
    this.store.markStale('room');
    return content.data;
  }

  async reactivate(id: string, on: string): Promise<Member> {
    const { content } = await this.store.request<Doc<Member>>(
      reactivateMember(id, on),
    );
    // Their room stay changed: the rooms table is read when next shown.
    this.store.markStale('room');
    return content.data;
  }

  async changeRole(id: string, role: NewRole): Promise<Member> {
    const { content } = await this.store.request<Doc<Member>>(
      changeRole(id, role),
    );
    return content.data;
  }

  async update(id: string, changes: MemberChanges): Promise<Member> {
    const { content } = await this.store.request<Doc<Member>>(
      updateMember(id, changes),
    );
    // Rooms lists people by name: the table is read when next shown.
    if (changes.name) this.store.markStale('room');
    this.session.showMember(content.data);
    return content.data;
  }

  /**
   * A member's current ID document, or null (owner and managers, B59). Read
   * each time: its image links end after 5 minutes.
   */
  async idDocument(id: string): Promise<IdDocument | null> {
    const { content } = await this.store.request<IdDocument | null>(
      getIdDocument(id),
    );
    return content;
  }

  /** Save a member's ID document; the list shows its type (B93). */
  async setIdDocument(id: string, fields: IdDocumentFields): Promise<Member> {
    const { content } = await this.store.request<Doc<Member>>(
      setIdDocument(id, fields),
    );
    this.session.showMember(content.data);
    return content.data;
  }

  /** Include a member with no room in the rent, or stop it (B128). */
  async setRentShare(id: string, sharesRent: boolean): Promise<Member> {
    const { content } = await this.store.request<Doc<Member>>(
      setRentShare(id, sharesRent),
    );
    // Everyone's share changed: the rooms table is read when next shown.
    this.store.markStale('room');
    return content.data;
  }

  /** Set a member's profile photo (owner and managers, Phase 2). */
  async setPhoto(id: string, attachmentId: string): Promise<Member> {
    const { content } = await this.store.request<Doc<Member>>(
      setMemberPhoto(id, attachmentId),
    );
    // A room's page shows it: the rooms are read when next shown.
    this.store.markStale('room');
    this.session.showMember(content.data);
    return content.data;
  }

  /** Send a code to a member's new phone or email (Phase 1c). */
  async sendContactCode(id: string, contact: string): Promise<CodeSent> {
    const { content } = await this.store.request<CodeSent>(
      requestMemberContactCode(id, contact),
    );
    return content;
  }

  /** Save a member's new phone or email with its code. */
  async setContact(id: string, contact: string, code: string): Promise<Member> {
    const { content } = await this.store.request<Doc<Member>>(
      setMemberContact(id, contact, code),
    );
    this.session.showMember(content.data);
    return content.data;
  }

  /** Stop a member logging in with their phone or their email. */
  async removeContact(id: string, kind: ContactKind): Promise<Member> {
    const { content } = await this.store.request<Doc<Member>>(
      removeMemberContact(id, kind),
    );
    this.session.showMember(content.data);
    return content.data;
  }
}

declare module '@ember/service' {
  interface Registry {
    members: MembersService;
  }
}
