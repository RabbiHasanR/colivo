import type { TOC } from '@ember/component/template-only';
import BillsPage from '../../../components/bill-categories/bills-page';
import type { BillsModel } from '../../../routes/authenticated/settings/bills';

const BillsTemplate: TOC<{ Args: { model: BillsModel } }> = <template>
  <BillsPage @bills={{@model.bills}} @readOnly={{@model.readOnly}} />
</template>;

export default BillsTemplate;
