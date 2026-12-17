/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#FAF9F6',
        well: '#F3F0E9',
        surface: '#FFFFFF',
        sidebar: '#222221',
        ink: '#181817',
        muted: '#6B6862',
        hairline: '#E2DED6',
        brand: {
          DEFAULT: '#F26100',
          hover: '#D95700',
          soft: '#FFF4ED',
        },
      },
      fontFamily: {
        editorial: ['Newsreader', 'Georgia', 'serif'],
        heading: ['Plus Jakarta Sans', 'system-ui', 'sans-serif'],
        sans: ['Plus Jakarta Sans', 'system-ui', 'sans-serif'],
        mono: ['IBM Plex Mono', 'monospace'],
      },
    },
  },
  plugins: [],
}
