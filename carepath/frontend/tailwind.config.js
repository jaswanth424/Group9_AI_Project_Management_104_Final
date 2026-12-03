import { dirname } from "node:path";
import { fileURLToPath } from "node:url";

// Anchor content paths to this folder (forward slashes for the glob matcher)
const here = dirname(fileURLToPath(import.meta.url)).split("\\").join("/");

/*
 * Palette: a ward in daylight. Deep forest green for the frame, sage-tinted neutrals for the page,
 * and three soft risk tints (clay, ochre, sage) that stay readable without shouting.
 * "slate" is redefined as sage-tinted greys so every screen picks up the same calm neutrals.
 */
/** @type {import('tailwindcss').Config} */
export default {
  content: [`${here}/index.html`, `${here}/src/**/*.{ts,tsx}`],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"DM Sans Variable"', '"DM Sans"', '"Segoe UI"', "system-ui", "sans-serif"],
      },
      colors: {
        slate: {
          50: "#f6f8f5", 100: "#eef2ec", 200: "#e2e8df", 300: "#cbd4c7", 400: "#98a59c",
          500: "#6a7971", 600: "#4f5d56", 700: "#3a4741", 800: "#27332e", 900: "#1a2521",
        },
        brand: {
          50: "#eef5ee", 100: "#dceadb", 200: "#bdd8bb", 300: "#94bf93", 500: "#2f6f5c",
          600: "#225c4c", 700: "#174639", 800: "#123a2f", 900: "#0d2b23",
        },
        forest: { DEFAULT: "#133a30", 600: "#1b4a3d", 700: "#133a30", 800: "#0f3028" },
        mint: { DEFAULT: "#d8e9cf", soft: "#e9f2e4", lime: "#cfe6a5" },
        canvas: "#f5f7f3",
        risk: {
          high: "#a8452f", "high-bg": "#fbebe5", "high-bar": "#cf7b65",
          mod: "#8f6410", "mod-bg": "#f8eed4", "mod-bar": "#d6b05c",
          low: "#4b6f43", "low-bg": "#e7efe1", "low-bar": "#93b388",
        },
      },
      borderRadius: { xl: "0.875rem", "2xl": "1.125rem" },
      fontSize: { "2xs": ["0.6875rem", "1rem"] },
    },
  },
  plugins: [],
};
