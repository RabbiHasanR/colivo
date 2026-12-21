import { SkipCache } from '@warp-drive/core/types/request';
import { apiUrl } from '../config';
import { readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

/** The new-home checklist (`GET /home/setup`). */
export type Setup = components['schemas']['SetupOut'];
export type SetupStep = components['schemas']['SetupStep'];

/**
 * The home's setup checklist. Never cached: nearly every setup save changes
 * it, and Home stops asking once setup is done (B65).
 */
export function getSetup() {
  return {
    url: apiUrl('home/setup'),
    method: 'GET' as const,
    cacheOptions: { [SkipCache]: true as const },
  };
}

/** Home's stat cards (`GET /home/summary`), and what I paid this month. */
export type HomeSummary = components['schemas']['HomeSummaryOut'];

/**
 * Home's summary. Never cached: nearly every save of money or meals changes
 * it, so Home asks each time it opens (B58).
 */
export function getSummary() {
  return {
    url: apiUrl('home/summary'),
    method: 'GET' as const,
    cacheOptions: { [SkipCache]: true as const },
  };
}

/** The home on Home & landlord (`HomeDetailsOut`), and what changes it. */
export type HomeDetails = components['schemas']['HomeDetailsOut'];
/** The home as a member sees it (B81). */
export type PublicHome = components['schemas']['HomeDetailsPublicOut'];
export type HomeChanges = components['schemas']['HomeDetailsPatch'];
export type LandlordFields = components['schemas']['LandlordIn'];
/** One of the landlord's rents, and what changes it (group 12). */
export type Rent = components['schemas']['RentOut'];
export type RentChange = components['schemas']['RentChangeIn'];

const HOME: Records = { resource: 'home' };

/** The home, its landlord's rent and the landlord; public facts for members. */
export function getHome() {
  return readRequest('home', HOME);
}

/** Change the home's name, address, lease start or landlord rent (owner). */
export function updateHome(changes: HomeChanges) {
  return saveRequest('PATCH', 'home', changes, HOME);
}

/** Save the landlord: name, phones and emails (owner). */
export function setLandlord(fields: LandlordFields) {
  return saveRequest('PUT', 'home/landlord', fields, { resource: 'contact' });
}

/** Change the landlord's rent from a month, with the reason (owner, B83). */
export function changeRent(change: RentChange) {
  return saveRequest('POST', 'home/rent-changes', change, HOME);
}

/** Remove a rent change that hasn't started, by its month's 1st (B101). */
export function removeRentChange(month: string) {
  return saveRequest('DELETE', `home/rent-changes/${month}`, undefined, HOME);
}

/** Add photos (finished uploads) of the home, saved together (owner only). */
export function addHomePhotos(attachmentIds: string[]) {
  return saveRequest(
    'POST',
    'home/photos',
    { attachment_ids: attachmentIds },
    HOME,
  );
}

/** Take a photo off the home; it is kept, marked removed (owner only). */
export function removeHomePhoto(attachmentId: string) {
  return saveRequest('DELETE', `home/photos/${attachmentId}`, undefined, HOME);
}
