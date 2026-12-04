import type { NextConfig } from "next";

/*
  The browser only ever talks to this site: src/proxy.ts forwards /api/workspace/ to the Django API (DJANGO_API_URL),
  so sign-in cookies are first-party and no cross-site settings are needed.
  Django's URLs end in a slash, so Next must not strip it before the request is forwarded.
*/

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
  { key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains" },
];

const nextConfig: NextConfig = {
  // The Docker image runs a self-contained server (see web/Dockerfile); Vercel and local dev ignore this
  output: process.env.DOCUTRUST_STANDALONE ? "standalone" : undefined,
  cacheComponents: true,
  poweredByHeader: false,
  skipTrailingSlashRedirect: true,
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
