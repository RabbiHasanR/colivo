import Component from '@glimmer/component';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import ReturnPage from '../../../components/expenses/return-page';
import type { Entry } from '../../../services/entries';

/**
 * Return or exchange (colivo-design/web/WebReturn.html): a save goes back
 * to the entry's page, which lists the return.
 */
export default class ReturnTemplate extends Component<{
  Args: { model: unknown };
}> {
  @service declare router: RouterService;

  @action saved(saved: Entry): void {
    this.router.transitionTo(
      'authenticated.expenses.entry',
      saved.original_id ?? '',
    );
  }

  <template><ReturnPage @onSaved={{this.saved}} /></template>
}
