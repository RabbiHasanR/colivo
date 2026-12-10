import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type { MealSession } from '../../services/meals';
import { refusalFrom } from '../../utils/refusal';
import Button from '../ui/button';
import Field from '../ui/field';
import FormDialog from '../ui/form-dialog';
import FormError from '../ui/form-error';
import TextInput from '../ui/text-input';

interface NewSessionDialogSignature {
  Args: {
    /** Called with every session once the new one is added. */
    onAdded: (sessions: MealSession[]) => void;
    onClose: () => void;
  };
}

/** "Add a session" on Home rules (B50): a name, a weight and a closing time. */
export default class NewSessionDialog extends Component<NewSessionDialogSignature> {
  @service declare meals: MealsService;

  @tracked name = '';
  @tracked weight = '1';
  @tracked closesAt = '';
  /** Why the API refused the add: a name in use (B52), or a bad value. */
  @tracked refusal: string | null = null;

  @action setName(name: string): void {
    this.name = name;
  }

  @action setWeight(weight: string): void {
    this.weight = weight;
  }

  @action setClosesAt(closesAt: string): void {
    this.closesAt = closesAt;
  }

  @action async add(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    let sessions: MealSession[];
    try {
      sessions = await this.meals.addSession({
        name: this.name,
        weight: this.weight,
        closes_at: this.closesAt,
      });
    } catch (error) {
      const refusal = refusalFrom(error);
      if (!refusal) throw error;
      this.refusal = refusal.message;
      return;
    }
    this.args.onAdded(sessions);
  }

  <template>
    <FormDialog
      @title="Add a session"
      @onClose={{@onClose}}
      data-test-new-session-dialog
    >
      <form class="flex flex-col gap-3" {{on "submit" this.add}}>
        <Field @label="Name" as |id|>
          <TextInput
            id={{id}}
            maxlength="30"
            required
            @value={{this.name}}
            @onInput={{this.setName}}
            data-test-new-session-name
          />
        </Field>
        <Field @label="Counts as (meals)" as |id|>
          <TextInput
            id={{id}}
            type="number"
            min="0.01"
            max="10"
            step="0.01"
            required
            @value={{this.weight}}
            @onInput={{this.setWeight}}
            data-test-new-session-weight
          />
        </Field>
        <Field @label="Closes at" as |id|>
          <TextInput
            id={{id}}
            type="time"
            required
            @value={{this.closesAt}}
            @onInput={{this.setClosesAt}}
            data-test-new-session-closes-at
          />
        </Field>
        {{#if this.refusal}}
          <FormError data-test-new-session-error>{{this.refusal}}</FormError>
        {{/if}}
        <Button
          type="submit"
          class="mt-2 w-full"
          data-test-new-session-save
        >Add</Button>
      </form>
    </FormDialog>
  </template>
}
