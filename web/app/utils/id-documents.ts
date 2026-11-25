import type { UploadedFile } from './files';

/** The kinds of ID a member can give: the API's `IdDocType` (FR-60). */
export type IdDocType =
  'nid' | 'passport' | 'driving_licence' | 'birth_certificate' | 'student_id';

/** Each kind of ID, in the design's order (WebMembers.html's ID type). */
export const ID_TYPE_CHOICES: Array<{ value: IdDocType; label: string }> = [
  { value: 'nid', label: 'NID' },
  { value: 'passport', label: 'Passport' },
  { value: 'driving_licence', label: 'Driving licence' },
  { value: 'birth_certificate', label: 'Birth certificate' },
  { value: 'student_id', label: 'Student ID' },
];

/** An ID's kind as people read it: "NID", "Driving licence". */
export function idTypeLabel(type: IdDocType): string {
  return ID_TYPE_CHOICES.find((choice) => choice.value === type)!.label;
}

/** An ID document being filled in: its kind, number, and uploaded images. */
export interface IdDraft {
  docType: IdDocType;
  number: string;
  front: UploadedFile | null;
  back: UploadedFile | null;
}

/** Nothing filled in yet: NID chosen, as the design's select shows. */
export const NO_ID: IdDraft = {
  docType: 'nid',
  number: '',
  front: null,
  back: null,
};

/** What saving an ID sends (the API's `IdDocumentIn`). */
export interface IdDocumentFields {
  doc_type: IdDocType;
  number: string;
  front_id: string;
  back_id: string | null;
}

/** Whether an ID of this kind has a back to upload: all but a passport. */
export function hasBack(type: IdDocType): boolean {
  return type !== 'passport';
}

/**
 * What to send for a draft, or null until its front is uploaded (the ID is
 * optional; the API checks the number and the back).
 */
export function idDocumentFrom(draft: IdDraft): IdDocumentFields | null {
  if (!draft.front) return null;
  return {
    doc_type: draft.docType,
    number: draft.number,
    front_id: draft.front.id,
    back_id: draft.back?.id ?? null,
  };
}
