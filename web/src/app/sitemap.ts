import type { MetadataRoute } from "next";

import { siteUrl } from "@/lib/site";

export default function sitemap(): MetadataRoute.Sitemap {
  const updated = new Date();

  return [
    { url: siteUrl, lastModified: updated, changeFrequency: "weekly", priority: 1 },
    ...["founders", "pricing", "security", "contact", "status", "changelog"].map((page) => ({ url: `${siteUrl}/${page}`, lastModified: updated, changeFrequency: "monthly" as const, priority: 0.6 })),
    { url: `${siteUrl}/privacy`, lastModified: updated, changeFrequency: "yearly", priority: 0.5 },
    { url: `${siteUrl}/terms`, lastModified: updated, changeFrequency: "yearly", priority: 0.5 },
  ];
}
