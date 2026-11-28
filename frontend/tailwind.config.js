import { dirname } from "node:path";
import { fileURLToPath } from "node:url";

// Anchor content paths to this folder (forward slashes for the glob matcher)
const here = dirname(fileURLToPath(import.meta.url)).split("\\").join("/");

/** @type {import('tailwindcss').Config} */
export default {
  content: [`${here}/index.html`, `${here}/src/**/*.{ts,tsx}`],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Segoe UI"', "system-ui", "-apple-system", "Roboto", "Helvetica Neue", "Arial", "sans-serif"],
      },
      colors: {
        brand: { 50: "#eef6f8", 100: "#d5e9ee", 500: "#1f7a8c", 600: "#17657a", 700: "#124f60", 900: "#0b2f3a" },
      },
    },
  },
  plugins: [],
};
