import type { TOC } from '@ember/component/template-only';
import BillsToPayPage from '../../components/bills/bills-to-pay-page';
import type { BillsToPayModel } from '../../routes/authenticated/bills-to-pay';

/** Bills to pay (colivo-design/web/WebBillsToPay.html). */
const BillsToPayTemplate: TOC<{ Args: { model: BillsToPayModel } }> = <template>
  <BillsToPayPage @contacts={{@model.contacts}} />
</template>;

export default BillsToPayTemplate;
