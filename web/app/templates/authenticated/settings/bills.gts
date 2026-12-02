import type { TOC } from '@ember/component/template-only';
import BillsPage from '../../../components/bills/bills-page';
import type { BillsModel } from '../../../routes/authenticated/settings/bills';

const BillsTemplate: TOC<{ Args: { model: BillsModel } }> = <template>
  <BillsPage
    @bills={{@model.bills}}
    @contacts={{@model.contacts}}
    @readOnly={{@model.readOnly}}
  />
</template>;

export default BillsTemplate;
