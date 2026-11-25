import { apiRequest, jsonRequest } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A file about to be uploaded, and where to send it (a presigned POST). */
export type UploadFields = Schemas['UploadIn'];
export type Upload = Schemas['UploadOut'];
/** An uploaded file, and a link that opens one for about 5 minutes. */
export type Attachment = Schemas['AttachmentOut'];
export type FileLink = Schemas['LinkOut'];

/** Start an upload: the API checks it and says where to POST the file. */
export function startUpload(fields: UploadFields) {
  return jsonRequest('POST', 'attachments', fields);
}

/** The file is in the storage: the API checks it and marks it ready. */
export function finishUpload(id: string) {
  return apiRequest('POST', `attachments/${id}/finish`);
}

/** A link that opens a file for about 5 minutes (whoever may see it). */
export function fileLink(id: string) {
  return apiRequest('GET', `attachments/${id}/link`);
}
