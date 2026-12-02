import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type { HomeRules } from '../../services/home-rules';
import type SessionService from '../../services/session';
import Card from '../ui/card';
import HomeRulesForm from './home-rules-form';
import SettingsSections from './settings-sections';

interface HomeRulesPageSignature {
  Args: { rules: HomeRules | null };
}

/** Home rules (the card in colivo-design/web/WebSettings.html). */
export default class HomeRulesPage extends Component<HomeRulesPageSignature> {
  @service declare session: SessionService;

  /** A notice after saving the rules. */
  @tracked saved = false;

  /** The owner's form starts on choices; others wait for saved rules. */
  get showsRules(): boolean {
    return this.session.isOwner || this.args.rules !== null;
  }

  @action
  rulesSaved(): void {
    this.saved = true;
  }

  <template>
    <header class="flex flex-col gap-1">
      <p class="text-[13px] text-muted">Owner can change everything. Managers
        can add members and rooms, and change members' rooms.</p>
      <h1 class="text-3xl font-semibold">Home settings</h1>
    </header>
    <div class="flex flex-wrap items-start gap-4">
      <Card
        class="flex min-w-0 flex-[999_1_560px] flex-col gap-3 p-4"
        aria-labelledby="home-rules-title"
      >
        <h2
          id="home-rules-title"
          class="font-sans text-[17px] font-semibold"
        >Home rules</h2>
        {{#if this.saved}}
          <p
            class="text-sm text-primary"
            role="status"
            data-test-rules-saved
          >Rules saved.</p>
        {{/if}}
        {{#if this.showsRules}}
          <HomeRulesForm
            @rules={{@rules}}
            @canChange={{this.session.isOwner}}
            @onSaved={{this.rulesSaved}}
          />
        {{else}}
          <p class="text-sm text-muted" data-test-no-rules>No home rules yet.
            The owner sets them.</p>
        {{/if}}
      </Card>
      <SettingsSections class="min-w-0 flex-[1_1_280px]" />
    </div>
  </template>
}
