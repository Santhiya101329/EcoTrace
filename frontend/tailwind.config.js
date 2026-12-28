/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        'eco-dark': '#0B2E22',
        'eco-primary': '#0F7A4F',
        'eco-primary-hover': '#0C6340',
        'eco-lime': '#B7F36B',
        'eco-bg': '#F5F8F6',
        'eco-border': '#E3EBE6',
        'eco-muted': '#56685F',
        'eco-danger': '#B3261E',
        'eco-warning': '#8A5A00',
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'system-ui', '-apple-system', 'sans-serif'],
      },
      borderRadius: {
        card: '18px',
        input: '12px',
      },
      boxShadow: {
        card: '0 4px 20px rgba(11, 46, 34, 0.05)',
        soft: '0 10px 30px rgba(11, 46, 34, 0.08)',
      },
    },
  },
  plugins: [],
};
