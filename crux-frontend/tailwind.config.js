/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./hooks/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          DEFAULT: "#0B6E88",
          dark: "#0a5d74",
          light: "#E6F4F8",
        },
        secondary: {
          DEFAULT: "#0D2B52",
          light: "#5A6C80",
        },
        accent: {
          DEFAULT: "#FF6B57",
          dark: "#E85B48",
          light: "#FFF1EF",
        },
        background: "#F8FAFC",
        success: { DEFAULT: "#0F6E56", light: "#E1F5EE" },
        warning: { DEFAULT: "#BA7517", light: "#FAEEDA" },
        danger: { DEFAULT: "#A32D2D", light: "#FCEBEB" },
        purple: { DEFAULT: "#534AB7", light: "#EEEDFE" },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
        display: ["Space Grotesk", "Inter", "system-ui", "sans-serif"],
      },
      borderRadius: {
        xl: "0.875rem",
      },
      keyframes: {
        "slide-in": {
          from: { opacity: "0", transform: "translateY(8px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        "slide-in": "slide-in 0.2s ease-out",
      },
    },
  },
  plugins: [],
};
