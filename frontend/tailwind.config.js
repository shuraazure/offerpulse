/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        limepop: "#EBFC68",
        periwinkle: "#B9C2DE",
        charcoal: "#1C1C1C",
        cream: "#FAF9F5",
        sand: "#F1EFE6",
        coral: "#E85D4A",
        sage: "#2D6A4F",
        blush: "#F7D6E0",
        mint: "#C9E4CA",
      },
      fontFamily: {
        display: ['"Space Grotesk"', "sans-serif"],
        sans: ['"Plus Jakarta Sans"', "sans-serif"],
        mono: ['"JetBrains Mono"', "monospace"],
      },
      boxShadow: {
        pop: "4px 4px 0px #1C1C1C",
        "pop-sm": "2px 2px 0px #1C1C1C",
      },
    },
  },
  plugins: [],
};
