import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type UploadsService from '../../services/uploads';
import { StorageError } from '../../services/uploads';
import {
  checkFile,
  type FilePurpose,
  type UploadedFile,
} from '../../utils/files';
import { refusalFrom } from '../../utils/refusal';
import FormError from '../ui/form-error';

/** A finished upload: its attachment and the chosen file's name. */
export type Uploaded = UploadedFile;

interface FilePickerSignature {
  Element: HTMLDivElement;
  Args: {
    purpose: FilePurpose;
    /** The dashed button's words, e.g. "+ Add a photo (optional)". */
    label: string;
    onUploaded: (uploaded: Uploaded) => void;
  };
}

const NOT_UPLOADED = "The file didn't upload. Try again.";

/**
 * A dashed "+ …" button that uploads one chosen file straight to the
 * storage (B37): a file its purpose can't take is refused before sending.
 */
export default class FilePicker extends Component<FilePickerSignature> {
  @service declare uploads: UploadsService;

  @tracked uploading = false;
  /** Why the last file was refused, if it was. */
  @tracked error: string | null = null;

  @action
  async chosen(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    this.error = checkFile(this.args.purpose, file);
    if (this.error) return;
    this.uploading = true;
    try {
      const id = await this.uploads.upload(this.args.purpose, file);
      this.args.onUploaded({ id, name: file.name });
    } catch (error) {
      this.error = whyNot(error);
    } finally {
      this.uploading = false;
    }
  }

  <template>
    <div class="flex flex-col gap-1.5" ...attributes>
      <label
        class="flex min-h-12 cursor-pointer items-center justify-center rounded-field border-[1.5px] border-dashed border-check bg-surface px-3.5 text-[13px] font-semibold text-ink-soft focus-within:outline-2 focus-within:outline-primary hover:bg-page"
      >
        {{if this.uploading "Uploading…" @label}}
        <input
          type="file"
          class="sr-only"
          disabled={{this.uploading}}
          {{on "change" this.chosen}}
        />
      </label>
      {{#if this.error}}
        <FormError data-test-file-error>{{this.error}}</FormError>
      {{/if}}
    </div>
  </template>
}

/** What the picker says when an upload fails: the API's words, or try again. */
function whyNot(error: unknown): string {
  if (error instanceof StorageError) return NOT_UPLOADED;
  const refusal = refusalFrom(error);
  if (!refusal) throw error;
  return refusal.message ?? NOT_UPLOADED;
}
