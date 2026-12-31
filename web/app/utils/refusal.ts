import { ApiError } from './api-error';

/** Why the API refused a form: messages per field (422), or one message. */
export interface Refusal {
  fieldErrors: Record<string, string[]>;
  message: string | null;
}

/**
 * What a form shows for a failed request, or null when it wasn't the API
 * refusing (no response, a bug): then the form lets the error through.
 */
export function refusalFrom(error: unknown): Refusal | null {
  if (!(error instanceof ApiError) || error.status === null) return null;
  if (error.kind === 'validation') {
    return { fieldErrors: error.fieldErrors, message: null };
  }
  return { fieldErrors: {}, message: error.message };
}

/**
 * The field errors of one nested object, keyed without its name:
 * `{ "id_document.number": [...] }` under `id_document` is `{ number: [...] }`.
 */
export function fieldErrorsUnder(
  fieldErrors: Record<string, string[]>,
  name: string,
): Record<string, string[]> {
  const prefix = `${name}.`;
  return Object.fromEntries(
    Object.entries(fieldErrors)
      .filter(([field]) => field.startsWith(prefix))
      .map(([field, errors]) => [field.slice(prefix.length), errors]),
  );
}

/**
 * What an entry's form shows for a failed save. An edit's or a correction's
 * field errors come under the entry's kind ("grocery.amount"); one about
 * several fields, "The shared part can't be more than the total.", is the
 * form's message.
 */
export function entryRefusal(error: unknown, kind: string): Refusal | null {
  const refusal = refusalFrom(error);
  if (!refusal) return null;
  const { fieldErrors, message } = refusal;
  const whole = (fieldErrors[kind] ?? fieldErrors['base'])?.[0];
  return {
    fieldErrors: { ...fieldErrors, ...fieldErrorsUnder(fieldErrors, kind) },
    message: message ?? whole?.replace('Value error, ', '') ?? null,
  };
}

/** The form's own checks as a refusal, or null when they all pass (B61). */
export function checksRefusal(
  fieldErrors: Record<string, string[]>,
): Refusal | null {
  return Object.keys(fieldErrors).length > 0
    ? { fieldErrors, message: null }
    : null;
}
