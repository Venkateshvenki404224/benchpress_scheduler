import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import frappeui from 'frappe-ui/vite'
import { bundleReport } from './scripts/check-bundle.mjs'

const here = path.dirname(fileURLToPath(import.meta.url))

// Built inside the bench container (`yarn build`); the Vite dev server is not used. The app is symlinked into the bench
// (apps/benchpress_scheduler -> /workspace/scheduler-app), so the plugin cannot infer the layout: paths are explicit.
// www/scheduler.html is the host shell; scripts/build-frontend.sh derives www/book.html from it.
export default defineConfig({
  plugins: [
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
    // T-14: writes .reports/bundle.json (gitignored) for `yarn check:bundle`: static-import closures, gzip 9.
    bundleReport(),
  ],
  resolve: {
    alias: [
      { find: '@', replacement: path.resolve(here, 'src') },
      // Only frappe-ui's data layer (setConfig, createResource), without the stylesheets its root barrel pulls in
      // (vue-sonner's among them): see src/lib/frappeData.ts. `yarn check:bundle` fails if a chunk carries data-sonner.
      { find: /^frappe-ui$/, replacement: path.resolve(here, 'src/lib/frappeData.ts') },
    ],
  },
  // The bind mount delivers no inotify events for edits made on the macOS host: poll in watch mode only.
  ...(process.argv.includes('--watch')
    ? { build: { watch: { chokidar: { usePolling: true, interval: 700 } } } }
    : {}),
})
