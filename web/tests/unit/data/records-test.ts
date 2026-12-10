import { module, test } from 'qunit';
import { createRecordsHandler } from 'colivo-web/data/handlers/records';
import type { AppRequest, NextFn } from 'colivo-web/data/handlers/types';

/** A `next` that answers with `content`, as the envelope handler would. */
function respondWith<T>(content: T): NextFn<T> {
  return (request) => Promise.resolve({ request, content });
}

/** What the records handler makes of `content` for `request`. */
function reshape(request: AppRequest, content: unknown): Promise<unknown> {
  return createRecordsHandler().request({ request }, respondWith(content));
}

module('Unit | Data | records handler', function () {
  test('turns answers into records by the type the request names, and leaves other answers alone', async function (assert) {
    // GIVEN answers to requests naming a record type, and one naming none
    // WHEN  each passes through the records handler
    // THEN  a list becomes records, a single answer one record (its type as
    //       id when it has none), a list inside an object records with the
    //       rest as meta, nothing stays null; the unnamed answer is untouched
    const room = { id: 'r1', name: 'Room B', beds: 2 };
    const cases: Array<[string, AppRequest, unknown, unknown]> = [
      [
        'a list',
        { options: { resource: 'room' } },
        [room],
        {
          data: [
            { type: 'room', id: 'r1', attributes: { name: 'Room B', beds: 2 } },
          ],
        },
      ],
      [
        'one answer',
        { options: { resource: 'room' } },
        room,
        {
          data: {
            type: 'room',
            id: 'r1',
            attributes: { name: 'Room B', beds: 2 },
          },
        },
      ],
      [
        'an answer with no id',
        { options: { resource: 'home' } },
        { name: 'Our Flat' },
        {
          data: { type: 'home', id: 'home', attributes: { name: 'Our Flat' } },
        },
      ],
      [
        'a list inside an object',
        { options: { resource: 'room', list: 'rooms' } },
        { rooms: [room], rent_total: '7775.00' },
        {
          data: [
            { type: 'room', id: 'r1', attributes: { name: 'Room B', beds: 2 } },
          ],
          meta: { rent_total: '7775.00' },
        },
      ],
      [
        'nothing',
        { options: { resource: 'id-document' } },
        null,
        { data: null },
      ],
      ['no type named', {}, { sent: true }, { sent: true }],
    ];

    for (const [label, request, content, expected] of cases) {
      assert.deepEqual(await reshape(request, content), expected, label);
    }
  });

  test('names one answer by the field the request gives, so each month is its own record', async function (assert) {
    // GIVEN November's meal grid, asked for naming its `month` as the id
    // WHEN  it passes through the records handler
    // THEN  it becomes the meal-month record 2026-11-01, `month` kept
    const request = { options: { resource: 'meal-month', id: 'month' } };

    const reshaped = await reshape(request, {
      month: '2026-11-01',
      total: '0',
    });

    assert.deepEqual(reshaped, {
      data: {
        type: 'meal-month',
        id: '2026-11-01',
        attributes: { month: '2026-11-01', total: '0' },
      },
    });
  });
});
