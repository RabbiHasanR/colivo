import Component from '@glimmer/component';
import { hash } from '@ember/helper';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { fundOf, heldBy, namesText } from '../../utils/funds';
import { formatTaka } from '../../utils/money';
import { firstName } from '../../utils/names';
import { buttonClasses } from '../ui/button';
import Tag from '../ui/tag';

/**
 * Home's "Home fund · you hold" card (colivo-design/web/WebKeeperHome.html),
 * for a holder of the home fund (B34): the cash they hold, and a handover
 * of it waiting.
 */
export default class HomeFundCard extends Component {
  @service declare funds: FundsService;
  @service declare session: SessionService;

  /** My holding of the home fund, if I hold it. */
  get mine(): Fund['holders'][number] | undefined {
    const fund = fundOf(this.funds.shown, 'home');
    return heldBy(fund, this.session.me?.membership.id ?? '');
  }

  /** Who my waiting handover goes to: "Rabbi"; none while none waits. */
  get handingTo(): string | undefined {
    const names = (this.mine?.handing_to ?? []).map((each) =>
      firstName(each.name),
    );
    return names.length ? namesText(names) : undefined;
  }

  /** "It stays with you, locked, until Rabbi confirms it." */
  get lockedText(): string {
    const many = (this.mine?.handing_to.length ?? 0) > 1;
    return `It stays with you, locked, until ${this.handingTo} ${many ? 'confirm' : 'confirms'} it.`;
  }

  <template>
    {{#let this.mine as |mine|}}
      {{#if mine}}
        <section
          aria-label="Home fund you hold"
          class="flex flex-col gap-2.5 rounded-card border border-divider bg-surface px-5.5 py-5"
          data-test-home-fund-card
        >
          <div class="flex items-baseline justify-between gap-3">
            <span class="text-[13px] text-muted">Home fund · you hold</span>
            <LinkTo
              @route="authenticated.funds"
              @query={{hash month=null}}
              class="text-[13px] font-semibold text-primary no-underline hover:text-primary-hover"
              data-test-home-fund-holders
            >All holders ›</LinkTo>
          </div>
          <div class="flex flex-wrap items-baseline justify-between gap-3">
            <span
              class="font-display text-[30px] font-semibold tabular-nums"
              data-test-home-fund-held
            >{{formatTaka mine.cash}}</span>
            {{#if this.handingTo}}
              <Tag @tone="brown" data-test-home-fund-handing>Handing to
                {{this.handingTo}}
                · waiting</Tag>
            {{/if}}
          </div>
          {{#if this.handingTo}}
            <span
              class="text-[13px] leading-normal text-muted"
              data-test-home-fund-locked
            >{{this.lockedText}}</span>
          {{/if}}
          <div>
            <LinkTo
              @route="authenticated.funds"
              @query={{hash fund="home" move="hand" month=null}}
              class={{buttonClasses "outline"}}
              data-test-home-fund-hand-over
            >Hand over cash</LinkTo>
          </div>
        </section>
      {{/if}}
    {{/let}}
  </template>
}
