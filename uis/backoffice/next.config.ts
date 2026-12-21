import path from "node:path";
import type { NextConfig } from "next";

// The repo root, so Turbopack can resolve the shared package in packages/shared.
const monorepoRoot = path.join(__dirname, "../..");

const nextConfig: NextConfig = {
  transpilePackages: ["@repo/shared-types"],
  turbopack: { root: monorepoRoot },
  outputFileTracingRoot: monorepoRoot,
};

export default nextConfig;
