import type { TOC } from '@ember/component/template-only';
import ContactPage from '../../../components/contacts/contact-page';
import type { ContactModel } from '../../../routes/authenticated/contacts/contact';

const ContactTemplate: TOC<{ Args: { model: ContactModel } }> = <template>
  {{#if @model.contact}}
    <ContactPage @contact={{@model.contact}} @canChange={{@model.canChange}} />
  {{/if}}
</template>;

export default ContactTemplate;
