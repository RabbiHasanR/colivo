import EmberRouter from '@embroider/router';
import config from 'colivo-web/config/environment';

export default class Router extends EmberRouter {
  location = config.locationType;
  rootURL = config.rootURL;
}

Router.map(function () {
  this.route('log-in');
  // Which home to act in, for a person in several (Phase 1b).
  this.route('choose-home');
  // Everything behind log-in; its index is the home page at "/".
  this.route('authenticated', { path: '' }, function () {
    this.route('members');
    // The home's contacts (Phase 2): every member; changes for the staff.
    this.route('contacts');
    // My profile (Phase 1c): your name, phone and email.
    this.route('profile');
    this.route('welcome');
    // Home settings (Phase 2): the hub, then one page per section.
    this.route('settings', function () {
      this.route('bills');
      this.route('home');
      this.route('rooms');
    });
  });
});
