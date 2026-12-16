import type { TOC } from '@ember/component/template-only';
import EntryPage from '../../../components/expenses/entry-page';

/** An entry on its own page (colivo-design/web/WebEntryHistory.html). */
const EntryTemplate: TOC<{ Args: { model: unknown } }> = <template>
  <EntryPage />
</template>;

export default EntryTemplate;
