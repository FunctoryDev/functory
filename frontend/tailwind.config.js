/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      height: {
        11: "2.75rem", // ✅ équivalent de h-11 manquant (44px)
      },
    },
  },
  plugins: [],
};