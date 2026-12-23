import { cleanListing } from '../../../listing-route';
const listing = cleanListing('/dermocosmetica', 'ing');
export const generateMetadata = listing.generateMetadata;
export default listing.Page;
