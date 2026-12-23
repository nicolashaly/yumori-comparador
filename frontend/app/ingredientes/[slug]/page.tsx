import { cleanListing } from '../../listing-route';
const listing = cleanListing('/explorar', 'ing');
export const generateMetadata = listing.generateMetadata;
export default listing.Page;
