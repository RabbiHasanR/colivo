import Service, { service } from '@ember/service';
import {
  addMember,
  changeRole,
  changeStay,
  deactivateMember,
  listMembers,
  listStays,
  reactivateMember,
  getIdDocument,
  setIdDocument,
  setMemberPhoto,
  setRentShare,
  undoLeaving,
  updateMember,
  type IdDocument,
  type IdDocumentFields,
  type Member,
  type MemberChanges,
  type MemberFields,
  type NewRole,
  type PublicMember,
  type Stay,
  type StayChanges,
  type StayMeals,
  type Stays,
  type StaysChanged,
} from '../data/builders/members';
import type { Doc } from '../data/builders/request';
import type SessionService from './session';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  IdDocument,
  Member,
  MemberChanges,
  MemberFields,
  PublicMember,
  Stay,
  StayChanges,
  StayMeal,
  StayMeals,
  Stays,
  StaysChanged,
} from '../data/builders/members';

/** The home's members: the owner and managers change them, members read. */
export default class MembersService extends Service {
  @service declare store: Store;
  @service declare session: SessionService;

  /** Whose edit form opens with their page, if Edit in the table was pressed. */
  private editingNext: string | null = null;

  /** Open a member's edit form when their page next opens (B132). */
  editNext(id: string): void {
    this.editingNext = id;
  }

  /** Whether their form opens now; only once. */
  takeEditing(id: string): boolean {
    const editing = this.editingNext === id;
    this.editingNext = null;
    return editing;
  }

  async list(): Promise<Member[]> {
    const { content } = await this.store.request<Doc<Member[]>>(listMembers());
    return content.data;
  }

  /**
   * The current members, to choose from: the owner and managers read
   * everyone and keep the active; a member reads the directory, which
   * lists only current members (B80). Plain copies, so emptying the cache
   * (choosing a home) never takes them off Home.
   */
  async current(): Promise<Array<{ id: string; name: string }>> {
    const members = this.session.isOwnerOrManager
      ? (await this.list()).filter((member) => member.status === 'active')
      : await this.directory();
    return members.map(({ id, name }) => ({ id, name }));
  }

  /** The current members, as another member sees them (B80). */
  async directory(): Promise<PublicMember[]> {
    const { content } =
      await this.store.request<Doc<PublicMember[]>>(listMembers());
    return content.data;
  }

  /** A member's stays, latest first (owner and managers, B4). */
  async stays(id: string): Promise<Stays> {
    return staysFrom(await this.store.request<Doc<Stay[]>>(listStays(id)));
  }

  /** Change a stay's dates; the answer is their stays and meals changed (B6). */
  async changeStay(
    id: string,
    stayId: string,
    changes: StayChanges,
  ): Promise<StaysChanged> {
    const answer = await this.store.request<Doc<Stay[]>>(
      changeStay(id, stayId, changes),
    );
    return this.afterStaysChanged(id, staysFrom(answer) as StaysChanged);
  }

  /** Undo the leaving that ended a stay (B15, B16): one stay, or back. */
  async undoLeaving(
    id: string,
    stayId: string,
    meals: StayMeals,
  ): Promise<StaysChanged> {
    const answer = await this.store.request<Doc<Stay[]>>(
      undoLeaving(id, stayId, meals),
    );
    return this.afterStaysChanged(id, staysFrom(answer) as StaysChanged);
  }

  /** What a change to someone's stays changes elsewhere; the answer back. */
  private afterStaysChanged(id: string, answer: StaysChanged): StaysChanged {
    // The card shows the answer; their page reads the stays when next open.
    this.store.markRequestStale(listStays(id));
    // Their join date, status and room follow their stays (B8, B16): the
    // answer has them as the list does, so their row is set, not read.
    const fields: Partial<Member> = { ...answer.member };
    delete fields.id;
    this.store.updateIfRead('member', id, fields);
    this.session.showMember(answer.member);
    // Meals were written or removed on the days that moved (B10, B11):
    // today's meals and the grids are read again when next shown.
    this.store.markStale('todays-meals');
    this.store.markStale('meal-month');
    // Someone back can pay again (Phase 5, B91).
    this.store.markStale('spendable');
    return answer;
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
    // Each share counts the members: the rooms table is read when next shown,
    // as is who can pay, in Add expense (Phase 5, B91).
    this.store.markStale('room');
    this.store.markStale('spendable');
    return content.data;
  }

  async deactivate(id: string, on: string): Promise<Member> {
    const { content } = await this.store.request<Doc<Member>>(
      deactivateMember(id, on),
    );
    // Their room stay and stay changed: both are read when next shown.
    this.store.markStale('room');
    this.store.markStale('stay');
    // Their meals from that day went: today's meals and the grids too.
    this.store.markStale('todays-meals');
    this.store.markStale('meal-month');
    // They can no longer pay (Phase 5, B91).
    this.store.markStale('spendable');
    return content.data;
  }

  async reactivate(id: string, on: string): Promise<Member> {
    const { content } = await this.store.request<Doc<Member>>(
      reactivateMember(id, on),
    );
    // Their room stay and stays changed, and they can pay again: all are
    // read when next shown.
    this.store.markStale('room');
    this.store.markStale('stay');
    this.store.markStale('spendable');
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
    // Rooms and Add expense list people by name: read when next shown.
    if (changes.name) {
      this.store.markStale('room');
      this.store.markStale('spendable');
    }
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

  /** Set a member's profile photo, or remove it with null (owner, managers). */
  async setPhoto(id: string, attachmentId: string | null): Promise<Member> {
    const { content } = await this.store.request<Doc<Member>>(
      setMemberPhoto(id, attachmentId),
    );
    // A room's page shows it: the rooms are read when next shown.
    this.store.markStale('room');
    this.session.showMember(content.data);
    return content.data;
  }
}

/** A member's stays as the API sends them: the records, and the meta. */
function staysFrom({ content }: { content: Doc<Stay[]> }): Stays {
  return { ...content.meta, stays: content.data } as Stays;
}

declare module '@ember/service' {
  interface Registry {
    members: MembersService;
  }
}
