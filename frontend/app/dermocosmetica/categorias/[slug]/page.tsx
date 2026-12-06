import { cleanListing } from '../../../listing-route';
const listing = cleanListing('/dermocosmetica', 'cat');
export const generateMetadata = listing.generateMetadata;
export default listing.Page;
