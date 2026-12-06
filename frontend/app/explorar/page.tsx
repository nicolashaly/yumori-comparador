import { sectionListing } from '../listing-route';
const listing = sectionListing('/explorar');
export const generateMetadata = listing.generateMetadata;
export default listing.Page;
