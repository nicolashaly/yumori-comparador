import { sectionListing } from '../listing-route';
const listing = sectionListing('/dermocosmetica');
export const generateMetadata = listing.generateMetadata;
export default listing.Page;
