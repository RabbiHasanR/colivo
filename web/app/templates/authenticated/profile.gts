import type { TOC } from '@ember/component/template-only';
import ProfilePage from '../../components/profile/profile-page';
import type { ProfileModel } from '../../routes/authenticated/profile';

const ProfileTemplate: TOC<{ Args: { model: ProfileModel } }> = <template>
  <ProfilePage @idDocument={{@model.idDocument}} />
</template>;

export default ProfileTemplate;
