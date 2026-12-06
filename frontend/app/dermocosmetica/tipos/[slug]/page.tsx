import { cleanListing } from '../../../listing-route';
const listing = cleanListing('/dermocosmetica', 'tipo');
export const generateMetadata = listing.generateMetadata;
export default listing.Page;
