import type { Config } from "tailwindcss";

// Quiet Career OS design tokens: warm-neutral surfaces, deep ink/navy text,
// slate secondary, restrained teal accent, accessible red for destructive.
const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        paper: "#F7F5F0",
        card: "#FFFFFF",
        ink: "#0E1A2B",
      },
      fontFamily: {
        sans: ["var(--font-geist-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-geist-mono)", "ui-monospace", "monospace"],
      },
      fontSize: {
        xs: ["12px", { lineHeight: "1.5" }],
        sm: ["14px", { lineHeight: "1.6" }],
        base: ["16px", { lineHeight: "1.6" }],
        lg: ["20px", { lineHeight: "1.5" }],
        xl: ["24px", { lineHeight: "1.4" }],
        "2xl": ["32px", { lineHeight: "1.25" }],
        "3xl": ["40px", { lineHeight: "1.2" }],
      },
      borderRadius: {
        lg: "8px",
        xl: "12px",
      },
      boxShadow: {
        card: "0 1px 2px rgba(14, 26, 43, 0.06)",
      },
    },
  },
  plugins: [],
};

export default config;
