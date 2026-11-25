import { SkipCache } from '@warp-drive/core/types/request';
import { apiUrl } from '../config';
import { apiRequest, jsonRequest } from './request';
import type { components } from '../types/api.generated';

/** The new-home checklist (`GET /home/setup`). */
export type Setup = components['schemas']['SetupOut'];
export type SetupStep = components['schemas']['SetupStep'];

/** The home's setup checklist. Not a stored record, so it skips the cache. */
export function getSetup() {
  return {
    url: apiUrl('home/setup'),
    method: 'GET' as const,
    cacheOptions: { [SkipCache]: true as const },
  };
}

/** The home on Home & landlord (`HomeDetailsOut`), and what changes it. */
export type HomeDetails = components['schemas']['HomeDetailsOut'];
export type HomeChanges = components['schemas']['HomeDetailsPatch'];
export type LandlordFields = components['schemas']['LandlordIn'];

function sendJson(method: 'PATCH' | 'PUT', path: string, body: unknown) {
  return {
    url: apiUrl(path),
    method,
    body: JSON.stringify(body),
    headers: new Headers({ 'Content-Type': 'application/json' }),
    cacheOptions: { [SkipCache]: true as const },
  };
}

/** The home, its landlord's rent and the landlord (owner and managers). */
export function getHome() {
  return {
    url: apiUrl('home'),
    method: 'GET' as const,
    cacheOptions: { [SkipCache]: true as const },
  };
}

/** Change the home's name, address, lease start or landlord rent (owner). */
export function updateHome(changes: HomeChanges) {
  return sendJson('PATCH', 'home', changes);
}

/** Save the landlord: name, phones and emails (owner). */
export function setLandlord(fields: LandlordFields) {
  return sendJson('PUT', 'home/landlord', fields);
}

/** Add a photo (a finished upload) of the home (owner only). */
export function addHomePhoto(attachmentId: string) {
  return jsonRequest('POST', 'home/photos', { attachment_id: attachmentId });
}

/** Take a photo off the home; it is kept, marked removed (owner only). */
export function removeHomePhoto(attachmentId: string) {
  return apiRequest('DELETE', `home/photos/${attachmentId}`);
}
