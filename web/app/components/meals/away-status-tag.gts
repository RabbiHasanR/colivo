import type { TOC } from '@ember/component/template-only';
import Tag, { type TagTone } from '../ui/tag';

/** The tag of away days not away yet (B15); approved ones have none. */
const TAGS: Record<string, { text: string; tone: TagTone }> = {
  pending: { text: 'Waiting for the owner or a manager', tone: 'brown' },
  declined: { text: 'Declined', tone: 'grey' },
};

function tagOf(status: string): { text: string; tone: TagTone } | undefined {
  return TAGS[status];
}

/** "Waiting for the owner or a manager" or "Declined", by away days' status. */
const AwayStatusTag: TOC<{
  Element: HTMLSpanElement;
  Args: { status: string };
}> = <template>
  {{#let (tagOf @status) as |tag|}}
    {{#if tag}}
      <Tag
        @tone={{tag.tone}}
        data-test-away-status
        ...attributes
      >{{tag.text}}</Tag>
    {{/if}}
  {{/let}}
</template>;

export default AwayStatusTag;
