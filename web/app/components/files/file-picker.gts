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
    /** The button's words, e.g. "+ Add a photo (optional)". */
    label: string;
    /**
     * How it looks (colivo-design/web): a dashed button (the default), a
     * brown dashed one for a required file (a receipt), a teal "+ Add …"
     * button, a 96×72 tile ("+" for home photos) or a 64px circle ("+ Photo").
     */
    look?: Look;
    /** The current image, shown in the tile or circle instead of the words. */
    imageUrl?: string | null;
    /** What a screen reader says when the words are only "+". */
    srLabel?: string;
    onUploaded: (uploaded: Uploaded) => void;
  };
}

const NOT_UPLOADED = "The file didn't upload. Try again.";

export type Look = 'dashed' | 'required' | 'add' | 'tile' | 'round';

const LOOKS: Record<Look, string> = {
  dashed:
    'min-h-12 rounded-field border-[1.5px] border-check px-3.5 text-[13px] text-ink-soft',
  required:
    'min-h-14 rounded-field border-[1.5px] border-owes px-3.5 text-[13px] text-owes-ink',
  add: 'min-h-9 rounded-field border border-primary px-3 text-[13px] text-primary',
  tile: 'h-[72px] w-24 rounded-field border-[1.5px] border-check text-[22px] text-muted',
  round: 'size-16 rounded-full border border-primary text-[11px] text-primary',
};

/** A picker's classes, also for `files-picker.gts`. */
export function lookClasses(look: Look = 'dashed'): string {
  return `flex cursor-pointer items-center justify-center overflow-hidden border-dashed bg-surface font-semibold focus-within:outline-2 focus-within:outline-primary hover:bg-page ${LOOKS[look]}`;
}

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
      <label class={{lookClasses @look}}>
        {{#if this.uploading}}
          Uploading…
        {{else if @imageUrl}}
          <img
            src={{@imageUrl}}
            alt={{@label}}
            class="size-full object-cover"
          />
        {{else if @srLabel}}
          <span aria-hidden="true">{{@label}}</span>
          <span class="sr-only">{{@srLabel}}</span>
        {{else}}
          {{@label}}
        {{/if}}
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
export function whyNot(error: unknown): string {
  if (error instanceof StorageError) return NOT_UPLOADED;
  const refusal = refusalFrom(error);
  if (!refusal) throw error;
  return refusal.message ?? NOT_UPLOADED;
}
