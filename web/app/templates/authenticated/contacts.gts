import type { TOC } from '@ember/component/template-only';
import ContactsPage from '../../components/contacts/contacts-page';
import type { ContactsModel } from '../../routes/authenticated/contacts';

const ContactsTemplate: TOC<{ Args: { model: ContactsModel } }> = <template>
  <ContactsPage
    @current={{@model.current}}
    @past={{@model.past}}
    @canChange={{@model.canChange}}
  />
</template>;

export default ContactsTemplate;
