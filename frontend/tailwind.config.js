/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          50:  '#f0f4fa',
          100: '#d9e3f2',
          200: '#b3c8e5',
          300: '#7da3d3',
          400: '#4d7ec0',
          500: '#2b5fa8',
          600: '#1e3a5f',
          700: '#162d4d',
          800: '#0f2038',
          900: '#091526',
        },
        gold: {
          50:  '#fdf9ed',
          100: '#faf0cc',
          200: '#f4db8a',
          300: '#ecc24c',
          400: '#c8a04b',
          500: '#a8842e',
          600: '#8a6a1f',
          700: '#6d521a',
          800: '#523d14',
          900: '#3a2b0d',
        },
        cream: '#f8f5f0',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        display: ['Georgia', 'serif'],
      },
      boxShadow: {
        card: '0 2px 12px rgba(15,32,56,0.08)',
        'card-hover': '0 8px 32px rgba(15,32,56,0.14)',
      },
    },
  },
  plugins: [],
}
