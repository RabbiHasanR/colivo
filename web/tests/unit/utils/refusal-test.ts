import { module, test } from 'qunit';
import { ApiError } from 'colivo-web/utils/api-error';
import { entryRefusal } from 'colivo-web/utils/refusal';

module('Unit | Utils | refusal', function () {
  test("an entry's refusal is shown on its fields, or on the form when it is about several", function (assert) {
    // GIVEN the API's 422s for groceries: an edit's, under the body's kind
    //       ("grocery.amount"), and a new entry's, under "base"
    // WHEN  a form reads them
    // THEN  a field's message is that field's, and one about the whole
    //       entry is the form's, without pydantic's "Value error, "
    const shared = "The shared part can't be more than the total.";
    const cases = [
      {
        fieldErrors: { 'grocery.amount': ['Not a number'] },
        field: 'Not a number',
        message: null,
      },
      {
        fieldErrors: { grocery: [`Value error, ${shared}`] },
        field: undefined,
        message: shared,
      },
      {
        fieldErrors: { base: [`Value error, ${shared}`] },
        field: undefined,
        message: shared,
      },
      {
        fieldErrors: { amount: ['Not a number'] },
        field: 'Not a number',
        message: null,
      },
    ];
    for (const { fieldErrors, field, message } of cases) {
      const refused = entryRefusal(
        new ApiError(
          'Validation Error',
          422,
          'validation',
          fieldErrors as unknown as Record<string, string[]>,
        ),
        'grocery',
      );

      const name = Object.keys(fieldErrors)[0];
      assert.strictEqual(refused?.fieldErrors['amount']?.[0], field, name);
      assert.strictEqual(refused?.message, message, name);
    }
  });
});
