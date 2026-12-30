import type { Config } from "tailwindcss";

/**
 * Design tokens. The look is an engineering student's graph-paper notebook:
 * navy ink, a red "pulse" signal, and one highlighter colour per category.
 */
const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        paper: "#EEF2F7",
        grid: "#D6DFEB",
        ink: { DEFAULT: "#13203B", soft: "#46536E", faint: "#7D889E" },
        pulse: "#FF3B5C",
        hl: {
          ai: "#C3B3FF",
          web: "#8FD8FF",
          dsa: "#FFE066",
          career: "#94E6B8",
          oss: "#FFBE80",
          cloud: "#A9C1FF",
          security: "#FFA8BF",
          startup: "#DDF27A",
        },
      },
      fontFamily: {
        display: ['"Bricolage Grotesque Variable"', "system-ui", "sans-serif"],
        serif: ['"Newsreader Variable"', '"Noto Serif Telugu"', '"Noto Serif Devanagari"', "Georgia", "serif"],
      },
      maxWidth: { page: "72rem" },
    },
  },
  plugins: [],
};

export default config;
