import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

const here = path.dirname(fileURLToPath(import.meta.url))
export default defineConfig({
  plugins: [vue()],
  resolve: { alias: { '@': path.resolve(here, 'src') } },
  // Default is node; component tests opt in with a `// @vitest-environment jsdom` first line.
  test: { environment: 'node', include: ['src/**/*.vitest.ts'], setupFiles: ['src/test-setup.ts'] },
})
