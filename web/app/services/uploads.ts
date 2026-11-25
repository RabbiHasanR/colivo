import Service, { service } from '@ember/service';
import { waitForPromise } from '@ember/test-waiters';
import {
  fileLink,
  finishUpload,
  startUpload,
  type Attachment,
  type FileLink,
  type Upload,
} from '../data/builders/files';
import { postToStorage } from '../data/storage';
import type { FilePurpose } from '../utils/files';
import type Store from './store';

// For components, which don't import the data layer.
export { StorageError } from '../data/storage';
export type { FileLink } from '../data/builders/files';

/** Files: uploaded straight to the private bucket, seen through links. */
export default class UploadsService extends Service {
  @service declare store: Store;

  /**
   * Upload a file: start it, send it to the storage, finish it. Tests wait
   * for all three steps, the storage's POST included.
   *
   * @returns The finished attachment's id.
   */
  upload(purpose: FilePurpose, file: File): Promise<string> {
    return waitForPromise(this.send(purpose, file));
  }

  /** A link that opens a file for about 5 minutes. */
  async link(id: string): Promise<FileLink> {
    const { content } = await this.store.request<FileLink>(fileLink(id));
    return content;
  }

  /**
   * Open a file in a new tab through a fresh link. The tab opens first, on
   * the click, so browsers don't block it while the link is fetched.
   */
  async open(id: string): Promise<void> {
    const tab = window.open('', '_blank');
    const { url } = await this.link(id);
    if (tab) tab.location.href = url;
  }

  private async send(purpose: FilePurpose, file: File): Promise<string> {
    const { content: started } = await this.store.request<Upload>(
      startUpload({
        purpose,
        content_type: file.type,
        size_bytes: file.size,
        filename: file.name,
      }),
    );
    await postToStorage(started.url, started.fields, file);
    await this.store.request<Attachment>(finishUpload(started.id));
    return started.id;
  }
}

declare module '@ember/service' {
  interface Registry {
    uploads: UploadsService;
  }
}
