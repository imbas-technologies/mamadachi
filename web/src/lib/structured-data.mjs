import { questions } from "../data/faq.mjs";
import { DESCRIPTION, ORG_ID, PRODUCT_ID, SHARE_IMAGE, SITE_NAME, SITE_URL } from "../data/site.mjs";

export function homepageJsonLd() {
  return {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "Organization",
        "@id": ORG_ID,
        name: "Imbas Technologies LLC",
        url: "https://imbas.tech",
        address: {
          "@type": "PostalAddress",
          addressLocality: "Brooklyn",
          addressRegion: "NY",
          addressCountry: "US",
        },
      },
      {
        "@type": "Product",
        "@id": PRODUCT_ID,
        name: SITE_NAME,
        description: DESCRIPTION,
        image: SHARE_IMAGE,
        url: `${SITE_URL}/`,
        brand: { "@id": ORG_ID },
        manufacturer: { "@id": ORG_ID },
      },
      {
        "@type": "FAQPage",
        "@id": `${SITE_URL}/#faq`,
        mainEntity: questions.map(([name, text]) => ({
          "@type": "Question",
          name,
          acceptedAnswer: {
            "@type": "Answer",
            text,
          },
        })),
      },
    ],
  };
}
