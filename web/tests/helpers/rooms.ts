import { http, HttpResponse } from 'msw';
import type { components } from 'colivo-web/data/types/api.generated';

/** Typed API bodies for rooms and home rules (Phase 2), shared by web tests. */
type Schemas = components['schemas'];
export type Room = Schemas['RoomOut'];
export type Rooms = Schemas['RoomsOut'];
export type HomeRules = Schemas['HomeRulesOut'];
type RoomFields = Schemas['RoomIn'];
type HomeRulesFields = Schemas['HomeRulesIn'];

/** A room of "Our Flat", with any field changed: Room B, empty, by default. */
export function room(fields: Partial<Room> = {}): Room {
  return {
    id: '01a1fd00-0000-7000-8000-0000000000b2',
    name: 'Room B',
    rent: '7775.00',
    beds: 2,
    people: [],
    each_pays: null,
    photo_url: null,
    ...fields,
  };
}

/** Room B of the October sheet: Hijam and Maruf, ৳3,887.50 each. */
export const roomB: Room = room({
  people: [
    { membership_id: '01a1fd00-0000-7000-8000-000000000011', name: 'Hijam' },
    { membership_id: '01a1fd00-0000-7000-8000-000000000010', name: 'Maruf' },
  ],
  each_pays: '3887.50',
});

/** Room A of the October sheet: one bed, nobody in it yet. */
export const roomA: Room = room({
  id: '01a1fd00-0000-7000-8000-0000000000b1',
  name: 'Room A',
  rent: '6670.00',
  beds: 1,
});

/**
 * The rooms list as the API sends it, with the All rooms row added up:
 * rent by room unless `fields` says otherwise.
 */
export function roomsBody(list: Room[], fields: Partial<Rooms> = {}): Rooms {
  const total = list.reduce((sum, each) => sum + Number(each.rent), 0);
  const people = list.reduce((sum, each) => sum + each.people.length, 0);
  return {
    rooms: [...list].sort((a, b) => a.name.localeCompare(b.name)),
    people,
    rent_total: total.toFixed(2),
    landlord_rent: null,
    rent_gap: null,
    rent_basis: 'by_room',
    rent_basis_change: null,
    members: people,
    share: null,
    ...fields,
  };
}

/**
 * `GET`, `POST`, `PATCH` and `DELETE /rooms` over an in-memory list starting
 * with `rooms`: a change shows in the next list, as on the real API.
 */
export function roomsApi(rooms: Room[] = []) {
  // Copies, so a change in one test never reaches the shared factories.
  const list = rooms.map((each) => structuredClone(each));
  const found = (id: unknown) => list.find((each) => each.id === id);
  const notFound = () =>
    HttpResponse.json(
      { success: false, message: 'Room not found.' },
      { status: 404 },
    );
  return [
    http.get('*/api/v1/rooms', () =>
      HttpResponse.json({
        success: true,
        message: 'Rooms',
        data: roomsBody(list),
      }),
    ),
    http.post('*/api/v1/rooms', async ({ request }) => {
      const fields = (await request.json()) as RoomFields;
      const added = room({
        id: `01a1fd00-0000-7000-8000-0000000001b${list.length}`,
        name: fields.name,
        rent: Number(fields.rent).toFixed(2),
        beds: fields.beds,
      });
      list.push(added);
      // The whole table, as the API answers a room change (group 9).
      return HttpResponse.json(
        { success: true, message: 'Room added', data: roomsBody(list) },
        { status: 201 },
      );
    }),
    http.patch('*/api/v1/rooms/:id', async ({ params, request }) => {
      const changed = found(params['id']);
      if (!changed) return notFound();
      const fields = (await request.json()) as Partial<RoomFields>;
      Object.assign(changed, {
        ...(fields.name === undefined ? {} : { name: fields.name }),
        ...(fields.beds === undefined ? {} : { beds: fields.beds }),
        ...(fields.rent === undefined
          ? {}
          : { rent: Number(fields.rent).toFixed(2) }),
      });
      return HttpResponse.json({
        success: true,
        message: 'Room saved',
        data: roomsBody(list),
      });
    }),
    http.delete('*/api/v1/rooms/:id', ({ params }) => {
      const removed = found(params['id']);
      if (!removed) return notFound();
      list.splice(list.indexOf(removed), 1);
      // The whole table, as the API answers since group 13.
      return HttpResponse.json({
        success: true,
        message: 'Room removed',
        data: roomsBody(list),
      });
    }),
  ];
}

/** Our Flat's rules: 2 months' deposit and notice, rent by room, changes equally. */
export const ourRules: HomeRules = {
  deposit_months: 2,
  notice_months: 2,
  rent_basis: 'by_room',
  rent_split: 'equal',
  rent_gap_policy: 'split_equally',
  starts_on: '2026-11-21',
  rent_basis_change: null,
};

/** `GET` and `PUT /home/rules`, starting with `rules` (none by default). */
export function homeRulesApi(rules: HomeRules | null = null) {
  let saved = rules;
  return [
    http.get('*/api/v1/home/rules', () =>
      HttpResponse.json({
        success: true,
        message: 'Home rules',
        ...(saved ? { data: saved } : {}),
      }),
    ),
    http.put('*/api/v1/home/rules', async ({ request }) => {
      const { rent_basis_from, ...fields } =
        (await request.json()) as HomeRulesFields;
      saved = {
        ...fields,
        starts_on: '2026-11-21',
        // Only a way chosen from next month waits, as on the real API.
        rent_basis_change:
          rent_basis_from === 'next_month'
            ? { rent_basis: fields.rent_basis, starts_on: '2026-12-01' }
            : null,
      };
      return HttpResponse.json({
        success: true,
        message: 'Home rules saved',
        data: saved,
      });
    }),
  ];
}
