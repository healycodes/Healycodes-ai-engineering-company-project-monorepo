import path from "node:path";
import type { NextConfig } from "next";

// The repo root, so Turbopack can resolve the shared package in packages/shared.
const monorepoRoot = path.join(__dirname, "../..");

const nextConfig: NextConfig = {
  transpilePackages: ["@repo/shared-types"],
  turbopack: { root: monorepoRoot },
  outputFileTracingRoot: monorepoRoot,
  images: {
    remotePatterns: [{ protocol: "https", hostname: "images.unsplash.com" }],
  },
  async redirects() {
    // Keep links to the old static pages working.
    return [
      { source: "/index.html", destination: "/", permanent: true },
      { source: "/application.html", destination: "/application", permanent: true },
    ];
  },
};

export default nextConfig;
