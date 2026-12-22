// A room that is not built yet: its question and what it will hold.
import { h } from '../core/controls.js';

export const placeholder = (id) => ({
  id,
  placeholder: true,
  async mount({ slots, t }) {
    slots.heading.textContent = t(`questions.${id}`);
    slots.lead.append(t(`soonText.${id}`), ' ', h('span.soon', null, `${t('soon')}.`));
    return { unmount() {} };
  },
});
