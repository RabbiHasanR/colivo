/** The storage refused a file, or didn't answer. */
export class StorageError extends Error {}

/**
 * Send one file straight to the private bucket with a presigned POST
 * (Phase 2): the API never sees the bytes. The file goes last, as S3 needs.
 *
 * @param url Where to POST, from the API.
 * @param fields The presigned POST's form fields, from the API.
 * @param file The file.
 * @throws StorageError When the storage refuses it or doesn't answer.
 */
export async function postToStorage(
  url: string,
  fields: Record<string, string>,
  file: File,
): Promise<void> {
  const form = new FormData();
  for (const [name, value] of Object.entries(fields)) form.append(name, value);
  form.append('file', file);
  let response: Response;
  try {
    // Not store.request(): the storage isn't the API. Its pipeline would add
    // the session cookie and the home header to a request to S3.
    // eslint-disable-next-line warp-drive/no-external-request-patterns
    response = await fetch(url, { method: 'POST', body: form });
  } catch {
    throw new StorageError('The storage did not answer.');
  }
  if (!response.ok) {
    throw new StorageError(`The storage answered ${response.status}.`);
  }
}
