import { http, HttpResponse } from 'msw';
import type { components } from 'colivo-web/data/types/api.generated';

/** Typed API bodies for uploads (Phase 2, group 5), shared by web tests. */
type Schemas = components['schemas'];
type UploadFields = Schemas['UploadIn'];
type Upload = Schemas['UploadOut'];
type Attachment = Schemas['AttachmentOut'];
type Link = Schemas['LinkOut'];

/** Where the mocked uploads go: the presigned POST's address. */
export const STORAGE_URL = 'http://storage.test/colivo';

/** A small PNG file called `name`, as a person would choose it. */
export function pngFile(name = 'front.png', size = 1024): File {
  return new File([new Uint8Array(size)], name, { type: 'image/png' });
}

/** What the mocked upload flow saw, for tests to check. */
export interface UploadLog {
  /** Each upload started: its id and what was asked. */
  started: Array<{ id: string } & UploadFields>;
  /** The keys of the files the storage got, each with a file in the form. */
  stored: string[];
  /** The ids of the uploads finished. */
  finished: string[];
}

/** An empty log for `uploadsApi`. */
export function uploadLog(): UploadLog {
  return { started: [], stored: [], finished: [] };
}

/**
 * The upload flow over the network: `POST /attachments` (a presigned POST to
 * `STORAGE_URL`), the POST to the storage itself, `POST
 * /attachments/:id/finish`, and `GET /attachments/:id/link`.
 */
export function uploadsApi(log: UploadLog = uploadLog()) {
  const uploads = new Map<string, UploadFields>();
  return [
    http.post('*/api/v1/attachments', async ({ request }) => {
      const fields = (await request.json()) as UploadFields;
      const id = `01a1fd00-0000-7000-8000-0000000f000${uploads.size}`;
      uploads.set(id, fields);
      log.started.push({ id, ...fields });
      const body: Upload = {
        id,
        url: STORAGE_URL,
        fields: {
          key: `homes/home/${id}`,
          'Content-Type': fields.content_type,
          policy: 'signed',
        },
      };
      return HttpResponse.json(
        { success: true, message: 'Upload started', data: body },
        { status: 201 },
      );
    }),
    http.post(STORAGE_URL, async ({ request }) => {
      const form = await request.formData();
      const key = form.get('key');
      if (typeof key === 'string' && form.get('file') instanceof File) {
        log.stored.push(key);
      }
      return new HttpResponse(null, { status: 204 });
    }),
    http.post('*/api/v1/attachments/:id/finish', ({ params }) => {
      const id = String(params['id']);
      const fields = uploads.get(id)!;
      log.finished.push(id);
      const body: Attachment = { id, status: 'ready', ...fields };
      return HttpResponse.json({
        success: true,
        message: 'Upload finished',
        data: body,
      });
    }),
    http.get('*/api/v1/attachments/:id/link', ({ params }) => {
      const body: Link = {
        url: `${STORAGE_URL}/view/${String(params['id'])}`,
        expires_at: '2026-11-21T10:05:00Z',
      };
      return HttpResponse.json({
        success: true,
        message: 'File link',
        data: body,
      });
    }),
  ];
}

type Contact = Schemas['ContactOut'];
type HomeDetails = Schemas['HomeDetailsOut'];
type FileRef = Schemas['DocumentIn'];

/** A small PDF called `name`. */
export function pdfFile(name = 'Lease agreement.pdf', size = 1258291): File {
  return new File([new Uint8Array(size)], name, { type: 'application/pdf' });
}

/** The link the mocked storage gives a file. */
export function viewUrl(id: string): string {
  return `${STORAGE_URL}/view/${id}`;
}

/** A finished upload as a record's document (`DocumentOut`). */
function documentFrom(log: UploadLog, id: string) {
  const file = log.started.find((each) => each.id === id)!;
  return {
    id,
    filename: file.filename,
    content_type: file.content_type,
    size_bytes: file.size_bytes,
  };
}

/**
 * `PUT /contacts/:id/photo`, `POST /contacts/:id/documents` and `DELETE
 * /contacts/:id/documents/:file` over `contacts`, changed in place, with the
 * files `log` saw uploaded.
 */
export function contactFilesApi(contacts: Contact[], log: UploadLog) {
  const answer = (data: Contact, status = 200) =>
    HttpResponse.json({ success: true, message: 'Contact', data }, { status });
  const found = (id: unknown) => contacts.find((each) => each.id === id)!;
  return [
    http.put('*/api/v1/contacts/:id/photo', async ({ params, request }) => {
      const changed = found(params['id']);
      const { attachment_id } = (await request.json()) as {
        attachment_id: string | null;
      };
      changed.photo_url = attachment_id ? viewUrl(attachment_id) : null;
      return answer(changed);
    }),
    http.post(
      '*/api/v1/contacts/:id/documents',
      async ({ params, request }) => {
        const changed = found(params['id']);
        const { attachment_id } = (await request.json()) as FileRef;
        changed.documents.push(documentFrom(log, attachment_id));
        return answer(changed, 201);
      },
    ),
    http.delete('*/api/v1/contacts/:id/documents/:file', ({ params }) => {
      const changed = found(params['id']);
      changed.documents = changed.documents.filter(
        (each) => each.id !== params['file'],
      );
      return answer(changed);
    }),
  ];
}

/**
 * `GET /home` answering `details` as it is now, and `POST` and `DELETE
 * /home/photos` over it, changed in place.
 */
export function homeApi(details: HomeDetails) {
  const answer = (status = 200) =>
    HttpResponse.json(
      { success: true, message: 'Home', data: details },
      { status },
    );
  return [
    http.get('*/api/v1/home', () => answer()),
    http.post('*/api/v1/home/photos', async ({ request }) => {
      const { attachment_id } = (await request.json()) as FileRef;
      details.photos.push({ id: attachment_id, url: viewUrl(attachment_id) });
      return answer(201);
    }),
    http.delete('*/api/v1/home/photos/:file', ({ params }) => {
      details.photos = details.photos.filter(
        (each) => each.id !== params['file'],
      );
      return answer();
    }),
  ];
}
