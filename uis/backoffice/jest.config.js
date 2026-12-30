/** Jest for the backoffice's TypeScript helpers (lib/). Run: npm test */
/** @type {import('jest').Config} */
module.exports = {
  preset: "ts-jest",
  testEnvironment: "jsdom",
  roots: ["<rootDir>/__tests__"],
  setupFiles: ["<rootDir>/jest.setup.ts"],
  moduleNameMapper: { "^@/(.*)$": "<rootDir>/$1" },
  transform: { "^.+\\.tsx?$": ["ts-jest", { tsconfig: { jsx: "react-jsx", esModuleInterop: true } }] },
  collectCoverageFrom: ["lib/auth.ts", "lib/incidentManager.ts", "lib/suppliers.ts", "lib/inventory.ts", "lib/telemetry.ts", "lib/telemetryReport.ts", "lib/reporting.ts", "lib/knowledge.ts", "lib/rfp.ts"],
  coverageThreshold: { global: { lines: 70 } },
};
