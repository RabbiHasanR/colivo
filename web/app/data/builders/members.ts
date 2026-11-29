import { apiRequest, jsonRequest } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A member of the home, for the members list (`MemberOut`). */
export type Member = Schemas['MemberOut'];
export type MemberFields = Schemas['MemberIn'];
export type MemberChanges = Schemas['MemberUpdateIn'];
export type NewRole = Schemas['RoleIn']['role'];
/** Which way to log in a change is about: `phone` or `email`. */
export type ContactKind = Schemas['ContactKind'];
/** A member's ID document, and what saving one sends (Phase 2). */
export type IdDocument = Schemas['IdDocumentOut'];
export type IdDocumentFields = Schemas['IdDocumentIn'];

/** Everyone in the home (owner and managers only). */
export function listMembers() {
  return apiRequest('GET', 'members');
}

/** Add a member; they get an SMS or email. */
export function addMember(fields: MemberFields) {
  return jsonRequest('POST', 'members', fields);
}

/** Change a member's name or join date. */
export function updateMember(id: string, changes: MemberChanges) {
  return jsonRequest('PATCH', `members/${id}`, changes);
}

/** Deactivate a member from a date (today or earlier). */
export function deactivateMember(id: string, on: string) {
  return jsonRequest('POST', `members/${id}/deactivate`, { on });
}

/** Reactivate a member from the date charges start again. */
export function reactivateMember(id: string, on: string) {
  return jsonRequest('POST', `members/${id}/reactivate`, { on });
}

/** Give or take away the Manager role (the owner only). */
export function changeRole(id: string, role: NewRole) {
  return jsonRequest('PUT', `members/${id}/role`, { role });
}

/** Send a code to a member's new phone or email, to confirm it. */
export function requestMemberContactCode(id: string, contact: string) {
  return jsonRequest('POST', `members/${id}/contact/code`, { contact });
}

/** Save a member's new phone or email with the code sent to it. */
export function setMemberContact(id: string, contact: string, code: string) {
  return jsonRequest('PUT', `members/${id}/contact`, { contact, code });
}

/** Stop a member logging in with their phone or their email. */
export function removeMemberContact(id: string, kind: ContactKind) {
  return apiRequest('DELETE', `members/${id}/contact/${kind}`);
}

/** A member's current ID document, if any (owner and managers, B59). */
export function getIdDocument(id: string) {
  return apiRequest('GET', `members/${id}/id-document`);
}

/** Save a member's ID document; their current one becomes replaced. */
export function setIdDocument(id: string, fields: IdDocumentFields) {
  return jsonRequest('PUT', `members/${id}/id-document`, fields);
}

/** Set a member's profile photo (a finished upload), or remove it with null. */
export function setMemberPhoto(id: string, attachmentId: string | null) {
  return jsonRequest('PUT', `members/${id}/photo`, {
    attachment_id: attachmentId,
  });
}
