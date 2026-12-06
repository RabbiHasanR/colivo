import Component from '@glimmer/component';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type HomeDetailsService from '../../services/home-details';
import type { HomeDetails } from '../../services/home-details';
import type { Photo } from '../../utils/files';
import type { Uploaded } from '../files/file-picker';
import PhotoTiles from '../files/photo-tiles';

interface HomePhotosSignature {
  Args: {
    photos: Photo[];
    /** The most photos the home can have. */
    most: number;
    /**
     * Photos were added or removed, and saved: the home the API answered.
     * Only the owner changes them; everyone else just looks.
     */
    onChanged?: (home: HomeDetails) => void;
  };
}

/** The home's photos on Home & landlord; each change is saved at once. */
export default class HomePhotos extends Component<HomePhotosSignature> {
  @service declare homeDetails: HomeDetailsService;

  @action renewLinks(): Promise<void> {
    return this.homeDetails.renewPhotoLinks();
  }

  @action
  async add(files: Uploaded[]): Promise<void> {
    const ids = files.map(({ id }) => id);
    this.args.onChanged?.(await this.homeDetails.addPhotos(ids));
  }

  @action
  async remove(id: string): Promise<void> {
    this.args.onChanged?.(await this.homeDetails.removePhoto(id));
  }

  <template>
    <PhotoTiles
      @whose="home"
      @photos={{@photos}}
      @most={{@most}}
      @alt="The home"
      @onShow={{this.renewLinks}}
      @onAdd={{if @onChanged this.add}}
      @onRemove={{if @onChanged this.remove}}
    />
  </template>
}
