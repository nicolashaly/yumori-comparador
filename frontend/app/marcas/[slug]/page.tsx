import { cleanListing } from '../../listing-route';
const listing = cleanListing('/explorar', 'marca');
export const generateMetadata = listing.generateMetadata;
export default listing.Page;
