/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        serif: ['"Newsreader"', "Georgia", "serif"],
        sans: ['"Inter"', "system-ui", "-apple-system", "sans-serif"],
      },
      colors: {
        cobalt: {
          50: "#EEF3FF",
          100: "#DBE6FE",
          600: "#0A45FF",
          700: "#0838D6",
        },
      },
    },
  },
  plugins: [],
};
