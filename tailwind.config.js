/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./templates/**/*.html",
    "./apps/web/**/*.py",
  ],
  theme: {
    extend: {
      colors: {
        mindo: {
          50: "#FFF7ED",
          100: "#FFEDD5",
          200: "#FED7AA",
          300: "#FDBA74",
          400: "#F59342",
          500: "#E67617",
          600: "#D1640D",
          700: "#B45109",
          800: "#92400E",
          900: "#78350F",
        },
        tealbrand: {
          50: "#F0F8F9",
          100: "#D9EEF0",
          200: "#B4DCE0",
          300: "#84C2C9",
          400: "#54A6B0",
          500: "#3E8E97",
          600: "#327A82",
          700: "#276168",
          800: "#1F4D53",
          900: "#163A3F",
        },
      },
    },
  },
  plugins: [],
};
