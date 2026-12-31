// The web build and client-side navigations use exactly the same landing-page copy.
import metadata from '../src/app/core/site-metadata.json' with { type: 'json' };

export const { publicSiteMetadata, socialImageUrl } = metadata;
