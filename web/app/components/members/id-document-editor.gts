import Component from '@glimmer/component';
import type Owner from '@ember/owner';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MembersService from '../../services/members';
import { waitForPromise } from '@ember/test-waiters';
import type { IdDocument, Member } from '../../services/members';
import { idDocumentFrom, NO_ID, type IdDraft } from '../../utils/id-documents';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';
import IdDocumentFields from './id-document-fields';
import IdDocumentRow from '../profile/id-document-row';

interface IdDocumentEditorSignature {
  Element: HTMLFormElement;
  Args: { member: Member; onSaved: (member: Member) => void };
}

/**
 * The Edit tab's ID document: add one, or replace the current one (the
 * old one is kept). The page makes a new one for each member.
 */
export default class IdDocumentEditor extends Component<IdDocumentEditorSignature> {
  @service declare members: MembersService;

  @tracked draft: IdDraft = NO_ID;
  @tracked refusal: Refusal | null = null;
  /** Their current ID, read when they have one, to view it (B59). */
  @tracked current: IdDocument | null = null;

  constructor(owner: Owner, args: IdDocumentEditorSignature['Args']) {
    super(owner, args);
    if (args.member.id_document_type) {
      void waitForPromise(this.loadCurrent());
    }
  }

  async loadCurrent(): Promise<void> {
    this.current = await this.members.idDocument(this.args.member.id);
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  /** Nothing to save until the front is uploaded. */
  get cannotSave(): boolean {
    return idDocumentFrom(this.draft) === null;
  }

  @action setDraft(draft: IdDraft): void {
    this.draft = draft;
  }

  @action
  async save(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const fields = idDocumentFrom(this.draft);
    if (!fields) return;
    this.refusal = null;
    try {
      await this.members.setIdDocument(this.args.member.id, fields);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onSaved(this.args.member);
  }

  <template>
    <form
      aria-label="ID document"
      data-test-id-document-editor
      ...attributes
      {{on "submit" this.save}}
    >
      <Stack>
        <h3 class="font-sans text-sm font-semibold">ID document</h3>
        {{#if this.current}}
          <IdDocumentRow
            @document={{this.current}}
            @whose="{{@member.name}}'s"
          />
        {{/if}}
        <IdDocumentFields
          @draft={{this.draft}}
          @onChange={{this.setDraft}}
          @label="+ ID front and back"
          @errors={{this.fieldErrors}}
        />
        {{#if this.refusal.message}}
          <FormError data-test-id-document-error>
            {{this.refusal.message}}
          </FormError>
        {{/if}}
        <Button
          type="submit"
          @variant="secondary"
          class="self-start"
          disabled={{this.cannotSave}}
          data-test-id-document-save
        >Save ID</Button>
      </Stack>
    </form>
  </template>
}
