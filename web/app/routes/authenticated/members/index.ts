import Route from '@ember/routing/route';
import type { MembersModel } from '../members';

/** The list of members, as `members` read it. */
export default class AuthenticatedMembersIndexRoute extends Route {
  model(): MembersModel {
    return this.modelFor('authenticated.members') as MembersModel;
  }
}
