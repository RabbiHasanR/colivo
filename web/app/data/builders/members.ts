import { apiRequest, readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A member of the home, for the members list (`MemberOut`). */
export type Member = Schemas['MemberOut'];
/** Someone as the home's other members see them (B80). */
export type PublicMember = Schemas['MemberPublicOut'];
export type MemberFields = Schemas['MemberIn'];
export type MemberChanges = Schemas['MemberUpdateIn'];
export type NewRole = Schemas['RoleIn']['role'];
/** A member's ID document, and what saving one sends (Phase 2). */
export type IdDocument = Schemas['IdDocumentOut'];
export type IdDocumentFields = Schemas['IdDocumentIn'];
/** A member's stays, latest first, and whether the viewer may change them. */
export type Stays = Schemas['StaysOut'];
export type Stay = Schemas['StayOut'];
export type StayChanges = Schemas['StayChangeIn'];
/** What they ate on the days a stay correction adds (B10). */
export type StayMeals = Schemas['StayMealsIn'];
export type StayMeal = Schemas['StayMealIn'];
/** A stay change's answer: the stays, and the meals written and removed. */
export type StaysChanged = Schemas['StaysChangedOut'];

const MEMBER: Records = { resource: 'member' };
/** A member's stays: stay records, with `editable` as the meta. */
const STAYS: Records = { resource: 'stay', list: 'stays' };

/** Everyone in the home; a member gets the current ones' public details. */
export function listMembers() {
  return readRequest('members', MEMBER);
}

/** A member's stays, latest first (owner and managers). */
export function listStays(id: string) {
  return readRequest(`members/${id}/stays`, STAYS);
}

/**
 * Change a stay's start or the day they left; the answer is their stays.
 * It doesn't replace the cached read: a refusal would empty it.
 */
export function changeStay(id: string, stayId: string, changes: StayChanges) {
  return saveRequest('PATCH', `members/${id}/stays/${stayId}`, changes, STAYS);
}

/** Undo the leaving that ended a stay; the answer is their stays. */
export function undoLeaving(id: string, stayId: string, meals: StayMeals) {
  return saveRequest(
    'POST',
    `members/${id}/stays/${stayId}/undo-leaving`,
    meals,
    STAYS,
  );
}

/** Add a member; they get an SMS or email. */
export function addMember(fields: MemberFields) {
  return saveRequest('POST', 'members', fields, MEMBER);
}

/** Change a member's name, join date, phone or email; null removes one. */
export function updateMember(id: string, changes: MemberChanges) {
  return saveRequest('PATCH', `members/${id}`, changes, MEMBER);
}

/** Deactivate a member from a date (today or earlier). */
export function deactivateMember(id: string, on: string) {
  return saveRequest('POST', `members/${id}/deactivate`, { on }, MEMBER);
}

/** Reactivate a member from the date charges start again. */
export function reactivateMember(id: string, on: string) {
  return saveRequest('POST', `members/${id}/reactivate`, { on }, MEMBER);
}

/** Give or take away the Manager role (the owner only). */
export function changeRole(id: string, role: NewRole) {
  return saveRequest('PUT', `members/${id}/role`, { role }, MEMBER);
}

/** A member's current ID document, if any; never cached: its links end (B94). */
export function getIdDocument(id: string) {
  return apiRequest('GET', `members/${id}/id-document`);
}

/** Save a member's ID document; the answer is the member, with its type. */
export function setIdDocument(id: string, fields: IdDocumentFields) {
  return saveRequest('PUT', `members/${id}/id-document`, fields, MEMBER);
}

/** Set a member's profile photo (a finished upload), or remove it with null. */
export function setMemberPhoto(id: string, attachmentId: string | null) {
  return saveRequest(
    'PUT',
    `members/${id}/photo`,
    {
      attachment_id: attachmentId,
    },
    MEMBER,
  );
}

/** Include a member with no room in the rent, or stop it (owner, B128). */
export function setRentShare(id: string, sharesRent: boolean) {
  return saveRequest(
    'PUT',
    `members/${id}/rent-share`,
    { shares_rent: sharesRent },
    MEMBER,
  );
}
