import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#FFFFFF",
        surface: "#FFFFFF",
        line: "#C5D1CB",
        ink: "#141816",
        secondary: "#3A4741",
        muted: "#4E5C55",
        saffron: "#B45309",
        saffron2: "#9A4308",
        cyan: "#0C6478",
        cyan2: "#0A5568",
        amber: "#7A5608",
        badge: "#1A160C",
        badgebd: "#5C4A1A",
        onsaffron: "#140B02",
      },
      fontFamily: {
        display: ["Space Grotesk", "sans-serif"],
        sans: ["Inter", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
