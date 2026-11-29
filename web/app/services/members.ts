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
  updateMember,
  type ContactKind,
  type IdDocument,
  type IdDocumentFields,
  type Member,
  type MemberChanges,
  type MemberFields,
  type NewRole,
} from '../data/builders/members';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  ContactKind,
  IdDocument,
  Member,
  MemberChanges,
  MemberFields,
} from '../data/builders/members';

/** The home's members, for the owner and managers. */
export default class MembersService extends Service {
  @service declare store: Store;

  async list(): Promise<Member[]> {
    const { content } = await this.store.request<Member[]>(listMembers());
    return content;
  }

  async add(fields: MemberFields): Promise<Member> {
    const { content } = await this.store.request<Member>(addMember(fields));
    return content;
  }

  async deactivate(id: string, on: string): Promise<Member> {
    const { content } = await this.store.request<Member>(
      deactivateMember(id, on),
    );
    return content;
  }

  async reactivate(id: string, on: string): Promise<Member> {
    const { content } = await this.store.request<Member>(
      reactivateMember(id, on),
    );
    return content;
  }

  async changeRole(id: string, role: NewRole): Promise<Member> {
    const { content } = await this.store.request<Member>(changeRole(id, role));
    return content;
  }

  async update(id: string, changes: MemberChanges): Promise<Member> {
    const { content } = await this.store.request<Member>(
      updateMember(id, changes),
    );
    return content;
  }

  /** A member's current ID document, or null (owner and managers, B59). */
  async idDocument(id: string): Promise<IdDocument | null> {
    const { content } = await this.store.request<IdDocument | undefined>(
      getIdDocument(id),
    );
    return content ?? null;
  }

  /** Save a member's ID document (owner and managers, Phase 2). */
  async setIdDocument(
    id: string,
    fields: IdDocumentFields,
  ): Promise<IdDocument> {
    const { content } = await this.store.request<IdDocument>(
      setIdDocument(id, fields),
    );
    return content;
  }

  /** Set a member's profile photo (owner and managers, Phase 2). */
  async setPhoto(id: string, attachmentId: string): Promise<Member> {
    const { content } = await this.store.request<Member>(
      setMemberPhoto(id, attachmentId),
    );
    return content;
  }

  /** Send a code to a member's new phone or email (Phase 1c). */
  async sendContactCode(id: string, contact: string): Promise<void> {
    await this.store.request(requestMemberContactCode(id, contact));
  }

  /** Save a member's new phone or email with its code. */
  async setContact(id: string, contact: string, code: string): Promise<Member> {
    const { content } = await this.store.request<Member>(
      setMemberContact(id, contact, code),
    );
    return content;
  }

  /** Stop a member logging in with their phone or their email. */
  async removeContact(id: string, kind: ContactKind): Promise<Member> {
    const { content } = await this.store.request<Member>(
      removeMemberContact(id, kind),
    );
    return content;
  }
}

declare module '@ember/service' {
  interface Registry {
    members: MembersService;
  }
}
