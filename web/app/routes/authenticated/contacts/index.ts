import Route from '@ember/routing/route';
import type { ContactsModel } from '../contacts';

/** The lists of contacts; Current as `contacts` read it. */
export default class AuthenticatedContactsIndexRoute extends Route {
  model(): ContactsModel {
    return this.modelFor('authenticated.contacts') as ContactsModel;
  }
}
