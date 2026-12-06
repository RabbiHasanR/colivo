import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { registerDestructor } from '@ember/destroyable';
import type Owner from '@ember/owner';
import { formatCountdown } from '../../utils/countdown';

interface CountdownSignature {
  Args: {
    /** The clock time it counts to, in milliseconds (`endsAt`); null: none. */
    until: number | null;
  };
  Blocks: {
    /** The time left as `4:59` (null for none), and whether it is over. */
    default: [left: string | null, over: boolean];
  };
}

const TICK_MS = 1000;

/**
 * The time left until `@until`. Each tick asks the clock again instead of
 * taking a second off, so it is right after the tab was in the background,
 * where browsers slow timers down (B98). A new `@until` starts it again.
 */
export default class Countdown extends Component<CountdownSignature> {
  @tracked ticks = 0;

  constructor(owner: Owner, args: CountdownSignature['Args']) {
    super(owner, args);
    const timer = setInterval(() => (this.ticks += 1), TICK_MS);
    registerDestructor(this, () => clearInterval(timer));
  }

  /** Seconds left now; read again on each tick. */
  get seconds(): number | null {
    void this.ticks;
    const { until } = this.args;
    return until === null ? null : (until - Date.now()) / 1000;
  }

  get left(): string | null {
    return this.seconds === null ? null : formatCountdown(this.seconds);
  }

  get over(): boolean {
    return this.seconds !== null && this.seconds <= 0;
  }

  <template>{{yield this.left this.over}}</template>
}
