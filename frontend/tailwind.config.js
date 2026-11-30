/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          950: "#080a0f",
          900: "#0d1119",
          850: "#121824",
          800: "#182030",
          700: "#243049",
        },
        parchment: {
          100: "#f5ecd8",
          300: "#d9c9a6",
          500: "#a99773",
        },
        gold: {
          300: "#e3c884",
          500: "#c9a44c",
          700: "#8a6c27",
        },
        ember: "#d97b55",
        moss: "#7fa88a",
      },
      fontFamily: {
        display: ["Georgia", "Cambria", "Times New Roman", "serif"],
        body: ["Inter", "Segoe UI", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
