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
    // The meal grid (Phase 3), a month at a time: `?month=2026-11-01`.
    this.route('meals');
    this.route('i-paid');
    // I paid a bill (Phase 5): `?bill=<id>` starts on that bill.
    this.route('pay-bill', { path: '/i-paid/bill' });
    // What the home still owes (Phase 5), a month at a time: `?month=`.
    this.route('bills-to-pay');
    // Expenses (Phase 4), a month at a time: `?month=2026-12-01`. Its tabs
    // are Groceries (the index) and Funds (group 4); Give money
    // for groceries (group 5) reads the same funds and members.
    this.route('expenses', function () {
      this.route('funds');
      this.route('give');
      this.route('handover');
      // Record a payment (Phase 5): the owner and managers only.
      this.route('payments', { path: '/payments/new' });
      // The month's bills, and a bill the home owes on its page (Phase 5).
      this.route('bills');
      this.route('bill', { path: '/bills/:bill_id' });
      // One entry, with its history (group 9).
      this.route('entry', { path: '/entries/:entry_id' });
      // Its return or exchange (Phase 5, group 6).
      this.route('return', { path: '/entries/:entry_id/return' });
    });
    // The list, and a member's own page (group 17).
    this.route('members', function () {
      this.route('member', { path: '/:member_id' });
    });
    // The home's contacts (Phase 2): every member; changes for the staff.
    // The lists, and a contact's own page (group 21).
    this.route('contacts', function () {
      this.route('contact', { path: '/:contact_id' });
    });
    // My profile (Phase 1c): your name, phone and email.
    this.route('profile');
    this.route('welcome');
    // Home settings (Phase 2), with members and contacts above: one page
    // each, linked from the sidebar, for every member.
    this.route('settings', function () {
      this.route('bills');
      // Who keeps the grocery fund and home fund (Phase 4).
      this.route('funds');
      this.route('home');
      this.route('rooms');
      // One room, opened from its row (group 15).
      this.route('room', { path: 'rooms/:room_id' });
      this.route('rules');
    });
  });
});
