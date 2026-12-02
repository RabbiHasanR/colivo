import { jsonRequest, readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A member of the home, for the members list (`MemberOut`). */
export type Member = Schemas['MemberOut'];
/** Someone as the home's other members see them (B80). */
export type PublicMember = Schemas['MemberPublicOut'];
export type MemberFields = Schemas['MemberIn'];
export type MemberChanges = Schemas['MemberUpdateIn'];
export type NewRole = Schemas['RoleIn']['role'];
/** Which way to log in a change is about: `phone` or `email`. */
export type ContactKind = Schemas['ContactKind'];
/** A member's ID document, and what saving one sends (Phase 2). */
export type IdDocument = Schemas['IdDocumentOut'];
export type IdDocumentFields = Schemas['IdDocumentIn'];

const MEMBER: Records = { resource: 'member' };
const ID_DOCUMENT: Records = { resource: 'id-document' };

/** Everyone in the home; a member gets the current ones' public details. */
export function listMembers() {
  return readRequest('members', MEMBER);
}

/** Add a member; they get an SMS or email. */
export function addMember(fields: MemberFields) {
  return saveRequest('POST', 'members', fields, MEMBER);
}

/** Change a member's name or join date. */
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

/** Send a code to a member's new phone or email, to confirm it. */
export function requestMemberContactCode(id: string, contact: string) {
  return jsonRequest('POST', `members/${id}/contact/code`, { contact });
}

/** Save a member's new phone or email with the code sent to it. */
export function setMemberContact(id: string, contact: string, code: string) {
  return saveRequest('PUT', `members/${id}/contact`, { contact, code }, MEMBER);
}

/** Stop a member logging in with their phone or their email. */
export function removeMemberContact(id: string, kind: ContactKind) {
  return saveRequest(
    'DELETE',
    `members/${id}/contact/${kind}`,
    undefined,
    MEMBER,
  );
}

/** A member's current ID document, if any (owner and managers, B59). */
export function getIdDocument(id: string) {
  return readRequest(`members/${id}/id-document`, ID_DOCUMENT);
}

/** Save a member's ID document; their current one becomes replaced. */
export function setIdDocument(id: string, fields: IdDocumentFields) {
  return saveRequest('PUT', `members/${id}/id-document`, fields, {
    ...ID_DOCUMENT,
    replaces: `members/${id}/id-document`,
  });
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
