import type { TOC } from '@ember/component/template-only';
import ProfilePage from '../../components/profile/profile-page';
import MyMealDefaults from '../../components/profile/my-meal-defaults';
import type { MealDefaults } from '../../services/meals';

/** My profile, with my default meals below my details. */
const ProfileTemplate: TOC<{ Args: { model: MealDefaults } }> = <template>
  <ProfilePage />
  <MyMealDefaults @defaults={{@model}} />
</template>;

export default ProfileTemplate;
