/** What a file is for: the API's `AttachmentPurpose`. */
export type FilePurpose =
  | 'profile_photo'
  | 'id_document'
  | 'contact_photo'
  | 'contact_document'
  | 'home_photo'
  | 'room_photo'
  | 'receipt';

/** A finished upload: its attachment's id and the chosen file's name. */
export interface UploadedFile {
  id: string;
  name: string;
}

/** A photo of the home or a room, and a 5-minute link that shows it. */
export interface Photo {
  id: string;
  url: string;
}

/** As much of a chosen file as the check needs. */
interface ChosenFile {
  type: string;
  size: number;
}

interface PurposeRule {
  types: readonly string[];
  maxBytes: number;
  typeMessage: string;
}

const MB = 1024 * 1024;
const IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp'] as const;
const IMAGE: PurposeRule = {
  types: IMAGE_TYPES,
  maxBytes: 5 * MB,
  typeMessage: 'Choose a JPEG, PNG or WebP image.',
};
const DOCUMENT: PurposeRule = {
  types: ['application/pdf', ...IMAGE_TYPES],
  maxBytes: 10 * MB,
  typeMessage: 'Choose a PDF, or a JPEG, PNG or WebP image.',
};

/**
 * What each purpose allows, as the API does (B37), so a wrong file is
 * refused before it is sent; the API checks again.
 */
const RULES: Record<FilePurpose, PurposeRule> = {
  profile_photo: IMAGE,
  id_document: IMAGE,
  contact_photo: IMAGE,
  contact_document: DOCUMENT,
  home_photo: IMAGE,
  room_photo: IMAGE,
  // A screenshot or photo of what was paid (FR-74).
  receipt: DOCUMENT,
};

/**
 * Why `file` can't be uploaded for `purpose`, or null when it can.
 *
 * @param purpose What the file is for.
 * @param file The chosen file's type and size.
 * @returns The API's words for a wrong type or a file over the limit.
 */
export function checkFile(
  purpose: FilePurpose,
  file: ChosenFile,
): string | null {
  const rule = RULES[purpose];
  if (!rule.types.includes(file.type)) return rule.typeMessage;
  if (file.size > rule.maxBytes) {
    return `That file is too big; the most is ${rule.maxBytes / MB} MB.`;
  }
  return null;
}

/** The types a purpose takes, for the browser's file chooser. */
export function acceptedTypes(purpose: FilePurpose): readonly string[] {
  return RULES[purpose].types;
}

const TYPE_NAMES: Record<string, string> = {
  'application/pdf': 'PDF',
  'image/jpeg': 'JPEG',
  'image/png': 'PNG',
  'image/webp': 'WebP',
};

/** A file's type as people read it: "PDF", "JPEG". */
export function fileTypeText(contentType: string): string {
  return TYPE_NAMES[contentType] ?? contentType;
}

/** A file's size as people read it: "1.2 MB", "350 KB". */
export function fileSizeText(bytes: number): string {
  if (bytes >= MB) return `${(bytes / MB).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}
