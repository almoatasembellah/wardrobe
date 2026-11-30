import { networkInterfaces } from "node:os";

import type { NextConfig } from "next";

// This machine's own LAN addresses (e.g. 192.168.x.x), so opening the dev site from a phone
// on the same Wi-Fi works without any setup. Dev-only: allowedDevOrigins has no effect in
// production builds.
const lanAddresses = Object.values(networkInterfaces())
  .flat()
  .filter((n): n is NonNullable<typeof n> => !!n && n.family === "IPv4" && !n.internal)
  .map((n) => n.address);

// Next.js blocks dev-server JS/HMR for any origin except localhost, which leaves the page
// un-hydrated (links work, buttons don't). Allow 127.0.0.1 and any extra hosts — e.g. this
// machine's LAN IP for testing on a phone — via DOLABA_DEV_ORIGINS="10.0.0.84,my-pc.local".
const extraDevOrigins = (process.env.DOLABA_DEV_ORIGINS ?? "")
  .split(",")
  .map((h) => h.trim())
  .filter(Boolean);

// The admin dashboard calls the API through this proxy so its session cookie is
// first-party (same origin as the page) and SameSite=Strict keeps working.
const apiTarget = process.env.DOLABA_API_PROXY ?? "http://127.0.0.1:8000";

const isDev = process.env.NODE_ENV !== "production";

// Content-Security-Policy. Next.js and the small boot script in the layout use inline
// scripts, so 'unsafe-inline' stays until nonces are added; everything else is locked to
// this site. Product photos come from many store CDNs, hence https: for images.
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob: https:" + (isDev ? " http://localhost:8000 http://127.0.0.1:8000" : ""),
  "font-src 'self' data:",
  `connect-src 'self'${isDev ? " ws: wss:" : ""}`,
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "object-src 'none'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: csp },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=()" },
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  allowedDevOrigins: ["127.0.0.1", ...lanAddresses, ...extraDevOrigins],
  async redirects() {
    return [{ source: "/", destination: "/ar", permanent: false }];
  },
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${apiTarget}/api/:path*` },
      { source: "/media/:path*", destination: `${apiTarget}/media/:path*` },
    ];
  },
};

export default nextConfig;
