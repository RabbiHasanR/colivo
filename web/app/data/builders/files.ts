import { apiRequest, jsonRequest } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A file about to be uploaded, and where to send it (a presigned POST). */
export type UploadFields = Schemas['UploadIn'];
export type Upload = Schemas['UploadOut'];
/** A link that opens a file for about 5 minutes. */
export type FileLink = Schemas['LinkOut'];

/** Start an upload: the API checks it and says where to POST the file. */
export function startUpload(fields: UploadFields) {
  return jsonRequest('POST', 'attachments', fields);
}

/** A link that opens a file for about 5 minutes (whoever may see it). */
export function fileLink(id: string) {
  return apiRequest('GET', `attachments/${id}/link`);
}
