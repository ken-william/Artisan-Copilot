/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#FAF9F6',
        surface: '#FFFFFF',
        sidebar: '#222221',
        ink: '#181817',
        muted: '#6B6862',
        hairline: '#E8E6E1',
        brand: {
          DEFAULT: '#F26100',
          hover: '#D95700',
          soft: '#FFF4ED',
        },
      },
      fontFamily: {
        heading: ['Raleway', 'system-ui', 'sans-serif'],
        sans: ['Open Sans', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
    },
  },
  plugins: [],
}
