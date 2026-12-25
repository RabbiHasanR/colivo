import type { TOC } from '@ember/component/template-only';
import IPaidPage from '../../components/i-paid/i-paid-page';
import type { IPaidModel } from '../../routes/authenticated/i-paid';

/** I paid (colivo-design/web/WebIPaid.html). */
const IPaidTemplate: TOC<{ Args: { model: IPaidModel } }> = <template>
  <IPaidPage @funds={{@model.funds}} @month={{@model.month}} />
</template>;

export default IPaidTemplate;
