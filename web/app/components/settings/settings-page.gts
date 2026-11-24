import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type { HomeRules } from '../../services/home-rules';
import type SessionService from '../../services/session';
import { roleLabel } from '../../utils/roles';
import Avatar from '../ui/avatar';
import Card from '../ui/card';
import HomeRulesForm from './home-rules-form';
import SettingsSections from './settings-sections';

interface SettingsPageSignature {
  Args: { rules: HomeRules | null };
}

/** Home settings, the hub (colivo-design/web/WebSettings.html). */
export default class SettingsPage extends Component<SettingsPageSignature> {
  @service declare session: SessionService;

  /** A notice after saving the rules. */
  @tracked saved = false;

  get name(): string {
    return this.session.me?.membership.name ?? '';
  }

  get role(): string {
    const role = this.session.me?.membership.role;
    return role ? roleLabel(role) : '';
  }

  @action
  rulesSaved(): void {
    this.saved = true;
  }

  <template>
    <header class="flex flex-col gap-1">
      <h1 class="text-3xl font-semibold">Home settings</h1>
    </header>
    <div class="flex flex-wrap items-start gap-4">
      <div class="flex min-w-0 flex-[999_1_560px] flex-col gap-4">
        <Card class="flex items-center gap-3 p-4" data-test-settings-who>
          <Avatar @name={{this.name}} />
          <div class="flex min-w-0 flex-col gap-0.5">
            <span class="font-semibold">{{this.name}}</span>
            <span class="text-[13px] text-muted">{{this.role}}</span>
            <span class="text-[13px] text-muted">Owner can change everything.
              Managers can add members and rooms, and change members' rooms.</span>
          </div>
        </Card>
        <Card
          class="flex flex-col gap-3 p-5"
          aria-labelledby="home-rules-title"
        >
          <h2 id="home-rules-title" class="font-sans text-lg font-semibold">Home
            rules</h2>
          {{#if this.saved}}
            <p
              class="text-sm text-primary"
              role="status"
              data-test-rules-saved
            >Rules saved.</p>
          {{/if}}
          <HomeRulesForm
            @rules={{@rules}}
            @canChange={{this.session.isOwner}}
            @onSaved={{this.rulesSaved}}
          />
        </Card>
      </div>
      <SettingsSections class="min-w-0 flex-[1_1_300px]" />
    </div>
  </template>
}
