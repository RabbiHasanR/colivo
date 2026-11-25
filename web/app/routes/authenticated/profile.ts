import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type ProfileService from '../../services/profile';
import type { IdDocument } from '../../services/profile';
import type SessionService from '../../services/session';
import type { Me } from '../../services/session';

/** What My profile shows: who you are, and your ID document (Phase 2). */
export interface ProfileModel {
  me: Me;
  idDocument: IdDocument | null;
}

/**
 * My profile: anyone logged in. It reads who they are again each time it
 * opens, so a phone or email changed elsewhere (Members, another browser)
 * shows at once.
 */
export default class AuthenticatedProfileRoute extends Route {
  @service declare session: SessionService;
  @service declare profile: ProfileService;

  async model(): Promise<ProfileModel> {
    const [me, idDocument] = await Promise.all([
      this.session.reloadMe(),
      this.profile.myIdDocument(),
    ]);
    return { me, idDocument };
  }
}
