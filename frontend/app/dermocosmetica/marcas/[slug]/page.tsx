import { cleanListing } from '../../../listing-route';
const listing = cleanListing('/dermocosmetica', 'marca');
export const generateMetadata = listing.generateMetadata;
export default listing.Page;
