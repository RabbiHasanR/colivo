import { apiRequest, jsonRequest } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** The home's rules (`HomeRulesOut`), and what saving them sends. */
export type HomeRules = Schemas['HomeRulesOut'];
export type HomeRulesFields = Schemas['HomeRulesIn'];

/** The home's rules; null until the owner first saves them. */
export function getHomeRules() {
  return apiRequest('GET', 'home/rules');
}

/** Save the home's rules, from today (owner only). */
export function saveHomeRules(fields: HomeRulesFields) {
  return jsonRequest('PUT', 'home/rules', fields);
}
