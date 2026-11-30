import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#0B0E0D",
        surface: "#111614",
        line: "#23302B",
        ink: "#ECEFEA",
        secondary: "#B8C2BC",
        muted: "#9AA59F",
        saffron: "#FF9F43",
        saffron2: "#FFC48A",
        cyan: "#5CC8E8",
        cyan2: "#9FE0F2",
        amber: "#F5C76B",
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
