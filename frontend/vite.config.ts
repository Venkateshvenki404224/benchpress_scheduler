import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig, type Plugin } from 'vite'
import vue from '@vitejs/plugin-vue'
import frappeui from 'frappe-ui/vite'

const here = path.dirname(fileURLToPath(import.meta.url))

// src/design/care.css is a verbatim copy of Care's theme and points its fonts at /assets/benchpress_care/fonts/.
// The copy must stay byte-identical, so the font path is rewritten here, at build time only.
function fontPath(): Plugin {
  const from = '/assets/benchpress_care/fonts/'
  const to = '/assets/benchpress_scheduler/fonts/'
  return {
    name: 'sched-font-path',
    // The CSS is inlined by postcss-import, so rewrite the finished CSS assets rather than care.css itself.
    generateBundle(_options, bundle) {
      for (const file of Object.values(bundle)) {
        if (file.type === 'asset' && file.fileName.endsWith('.css')) {
          file.source = String(file.source).replaceAll(from, to)
        }
      }
    },
  }
}

// Built inside the bench container (`yarn build`); the Vite dev server is not used. The app is symlinked into the bench
// (apps/benchpress_scheduler -> /workspace/scheduler-app), so the plugin cannot infer the layout: paths are explicit.
// www/scheduler.html is the host shell; scripts/build-frontend.sh derives www/book.html from it.
export default defineConfig({
  plugins: [
    fontPath(),
    frappeui({
      frontendRoute: '/scheduler',
      frappeProxy: false,
      buildConfig: {
        outDir: path.resolve(here, '../benchpress_scheduler/public/frontend'),
        indexHtmlPath: path.resolve(here, '../benchpress_scheduler/www/scheduler.html'),
        baseUrl: '/assets/benchpress_scheduler/frontend/',
      },
    }),
    vue(),
  ],
  resolve: {
    alias: { '@': path.resolve(here, 'src') },
  },
  // The bind mount delivers no inotify events for edits made on the macOS host: poll in watch mode only.
  ...(process.argv.includes('--watch')
    ? { build: { watch: { chokidar: { usePolling: true, interval: 700 } } } }
    : {}),
})
