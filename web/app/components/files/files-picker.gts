import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type UploadsService from '../../services/uploads';
import { acceptedTypes, checkFile, type FilePurpose } from '../../utils/files';
import FormError from '../ui/form-error';
import { lookClasses, whyNot, type Look, type Uploaded } from './file-picker';

/** A finished upload, with the file itself to show before it is saved. */
export interface Picked extends Uploaded {
  file: File;
}

interface FilesPickerSignature {
  Element: HTMLLabelElement;
  Args: {
    purpose: FilePurpose;
    /** The button's words, or "+" on a tile. */
    label: string;
    look: Look;
    /** What a screen reader says when the words are only "+". */
    srLabel?: string;
    /** How many may be picked, if there is a limit… */
    left?: number;
    /** …and what is said when more are: nothing is uploaded then. */
    overLimit?: string;
    /** The files that arrived, in the order picked: saves them together. */
    onUploaded: (files: Picked[]) => void | Promise<void>;
  };
}

/**
 * Like `file-picker.gts`, for one or several files at once (B108, B112): they
 * go to the storage together, then are handed over in one go. A file that
 * can't be used is named with why; the others go on.
 */
export default class FilesPicker extends Component<FilesPickerSignature> {
  @service declare uploads: UploadsService;

  @tracked uploading = false;
  @tracked tooMany = false;
  /** Why files weren't added: one line each. */
  @tracked problems: string[] = [];

  get accept(): string {
    return acceptedTypes(this.args.purpose).join(',');
  }

  @action
  async chosen(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const files = [...(input.files ?? [])];
    input.value = '';
    if (files.length === 0) return;
    this.problems = [];
    this.tooMany = files.length > (this.args.left ?? Infinity);
    if (this.tooMany) return;
    this.uploading = true;
    try {
      await this.add(files);
    } finally {
      this.uploading = false;
    }
  }

  private async add(files: File[]): Promise<void> {
    const sent = await Promise.all(files.map((file) => this.upload(file)));
    const uploaded = sent.filter((each) => each !== null);
    if (uploaded.length === 0) return;
    try {
      await this.args.onUploaded(uploaded);
    } catch (error) {
      this.problems = [...this.problems, whyNot(error)];
    }
  }

  /** The finished upload, or null when the file can't be used: it says why. */
  private async upload(file: File): Promise<Picked | null> {
    const { purpose } = this.args;
    let problem = checkFile(purpose, file);
    if (!problem) {
      try {
        return {
          id: await this.uploads.upload(purpose, file),
          name: file.name,
          file,
        };
      } catch (error) {
        problem = whyNot(error);
      }
    }
    this.problems = [...this.problems, `${file.name}: ${problem}`];
    return null;
  }

  <template>
    <label class={{lookClasses @look}} ...attributes>
      {{#if this.uploading}}
        <span class="text-[11px]" role="status">Uploading…</span>
      {{else if @srLabel}}
        <span aria-hidden="true">{{@label}}</span>
        <span class="sr-only">{{@srLabel}}</span>
      {{else}}
        {{@label}}
      {{/if}}
      <input
        type="file"
        class="sr-only"
        multiple
        accept={{this.accept}}
        disabled={{this.uploading}}
        {{on "change" this.chosen}}
      />
    </label>
    {{! Full width, so they go under the tiles they sit beside. }}
    {{#if this.tooMany}}
      <FormError
        class="basis-full"
        data-test-file-error
      >{{@overLimit}}</FormError>
    {{/if}}
    {{#each this.problems as |problem|}}
      <FormError class="basis-full" data-test-file-error>{{problem}}</FormError>
    {{/each}}
  </template>
}
