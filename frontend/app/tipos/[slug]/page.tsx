import { cleanListing } from '../../listing-route';
const listing = cleanListing('/explorar', 'tipo');
export const generateMetadata = listing.generateMetadata;
export default listing.Page;
