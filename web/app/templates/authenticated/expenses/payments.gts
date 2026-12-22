import type { TOC } from '@ember/component/template-only';
import RecordPaymentPage from '../../../components/payments/record-payment-page';
import type { ExpensesPaymentsModel } from '../../../routes/authenticated/expenses/payments';

/** Record a payment (colivo-design/web/WebPayments.html). */
const PaymentsTemplate: TOC<{ Args: { model: ExpensesPaymentsModel } }> =
  <template>
    <RecordPaymentPage @funds={{@model.funds}} @members={{@model.members}} />
  </template>;

export default PaymentsTemplate;
