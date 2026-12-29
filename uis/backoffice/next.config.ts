import path from "node:path";
import type { NextConfig } from "next";

// The repo root, so Turbopack can resolve the shared package in packages/shared.
const monorepoRoot = path.join(__dirname, "../..");

// In Docker the browser calls /backend/... on this app, and the Next.js server forwards it to the
// API by its Docker service name (API_INTERNAL_URL=http://api:8000). Without it, nothing changes.
const apiInternalUrl = process.env.API_INTERNAL_URL?.replace(/\/$/, "");

const nextConfig: NextConfig = {
  transpilePackages: ["@repo/shared-types"],
  turbopack: { root: monorepoRoot },
  outputFileTracingRoot: monorepoRoot,
  async rewrites() {
    return apiInternalUrl ? [{ source: "/backend/:path*", destination: `${apiInternalUrl}/:path*` }] : [];
  },
};

export default nextConfig;
