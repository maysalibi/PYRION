/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        pyrion: {
          midnight: "#151622",
          charcoal: "#20212D",
          elevated: "#272836",
          border: "#2E3042",
          cream: "#F5EBDD",
          lavender: "#C9B8E8",
          pink: "#F2C6D2",
          muted: "#AFA9C4",
          amber: "#D9A45B",
          crimson: "#D97985",
        },
      },
    },
  },
  plugins: [],
};
