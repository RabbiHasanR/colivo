import { http, HttpResponse } from 'msw';
import type { components } from 'colivo-web/data/types/api.generated';

/** Typed API bodies for the members list, shared by web tests. */
type Schemas = components['schemas'];
export type Member = Schemas['MemberOut'];
export type PublicMember = Schemas['MemberPublicOut'];
export type MemberFields = Schemas['MemberIn'];

/** A member of "Our Flat", with any field changed. */
export function member(fields: Partial<Member> = {}): Member {
  return {
    id: '01a1fd00-0000-7000-8000-000000000010',
    name: 'Maruf',
    phone: '+8801812345678',
    email: null,
    role: 'member',
    status: 'active',
    joined_on: '2026-11-21',
    room: null,
    coming_room: null,
    move_from: '2026-11-01',
    shares_rent: false,
    contact_editable: true,
    id_document_type: null,
    photo_url: null,
    away_until: null,
    still_holds: '0.00',
    ...fields,
  };
}

export const owner: Member = member({
  id: '01a1fd00-0000-7000-8000-000000000002',
  name: 'Rabbi Hasan',
  phone: '+8801712345678',
  role: 'owner',
  joined_on: '2026-11-01',
  move_from: '2026-11-01',
});

/** Someone as the home's other members see them (B80; Phase 3b: phones too). */
export function asPublicMember(full: Member): PublicMember {
  const { id, name, phone, email, role, joined_on, room, photo_url } = full;
  const { away_until } = full;
  return {
    id,
    name,
    phone,
    email,
    role,
    joined_on,
    room,
    photo_url,
    away_until,
  };
}

/** `GET /members` as a member sees it: current people, nothing private. */
export function publicMembersApi(members: Member[] = [owner, member()]) {
  return http.get('*/api/v1/members', () =>
    HttpResponse.json({
      success: true,
      message: 'Members',
      data: members
        .filter((each) => each.status === 'active')
        .map(asPublicMember),
    }),
  );
}

/**
 * `GET` and `POST /members` over an in-memory list starting with `members`:
 * a member added shows in the next list, as on the real API.
 */
export function membersApi(members: Member[] = [owner]) {
  const list = members.map((each) => ({ ...each }));
  return [
    http.get('*/api/v1/members', () =>
      HttpResponse.json({ success: true, message: 'Members', data: list }),
    ),
    http.post('*/api/v1/members', async ({ request }) => {
      const fields = (await request.json()) as MemberFields;
      const added = member({
        id: `01a1fd00-0000-7000-8000-0000000001${list.length}`,
        name: fields.name,
        role: fields.role ?? 'member',
        joined_on: fields.joined_on,
        id_document_type: fields.id_document?.doc_type ?? null,
      });
      list.push(added);
      return HttpResponse.json(
        { success: true, message: 'Member added', data: added },
        { status: 201 },
      );
    }),
    changeIn(list, 'put', 'role', (found, body) => {
      found.role = (body as { role: Member['role'] }).role;
    }),
    changeIn(list, 'post', 'deactivate', (found) => {
      found.status = 'inactive';
    }),
    changeIn(list, 'post', 'reactivate', (found) => {
      found.status = 'active';
    }),
    http.patch('*/api/v1/members/:id', async ({ params, request }) => {
      const found = list.find((each) => each.id === params['id'])!;
      Object.assign(found, await request.json());
      return HttpResponse.json({
        success: true,
        message: 'Member changed',
        data: found,
      });
    }),
    // A member's page reads their stays (Phase 3b): one from their join date.
    http.get('*/api/v1/members/:id/stays', ({ params }) => {
      const found = list.find((each) => each.id === params['id']);
      const stays = found?.joined_on
        ? [
            {
              id: `${found.id}-stay`,
              starts_on: found.joined_on,
              ends_on: null,
            },
          ]
        : [];
      return HttpResponse.json({
        success: true,
        message: 'Stays',
        data: { editable: true, stays },
      });
    }),
    // The owner's and managers' member page reads their away days (Phase
    // 3c): none. A test's own list goes before these handlers.
    http.get('*/api/v1/away-days', () =>
      HttpResponse.json({ success: true, message: 'Away days', data: [] }),
    ),
    // Members also loads the rooms (Phase 2); none unless a test adds some.
    http.get('*/api/v1/rooms', () =>
      HttpResponse.json({
        success: true,
        message: 'Rooms',
        data: {
          rooms: [],
          people: 0,
          rent_total: '0.00',
          landlord_rent: null,
          rent_gap: null,
          rent_basis: 'by_room',
          rent_basis_change: null,
          room_months: ['2026-11-01', '2026-12-01'],
        },
      }),
    ),
  ];
}

/** A change to one member of the in-memory list, answered with the member. */
function changeIn(
  list: Member[],
  method: 'put' | 'post',
  action: string,
  apply: (member: Member, body: unknown) => void,
) {
  return http[method](
    `*/api/v1/members/:id/${action}`,
    async ({ params, request }) => {
      const found = list.find((each) => each.id === params['id']);
      if (!found) {
        return HttpResponse.json(
          { success: false, message: 'Member not found.' },
          { status: 404 },
        );
      }
      apply(found, await request.json());
      return HttpResponse.json({
        success: true,
        message: 'Changed',
        data: found,
      });
    },
  );
}
