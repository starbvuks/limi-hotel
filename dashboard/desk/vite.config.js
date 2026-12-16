import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'
import { fileURLToPath } from 'node:url'
import { readFileSync } from 'node:fs'
import { parse } from 'vue/compiler-sfc'

// Share the existing FlowFuse client's passkey, polling and grant lifecycle.
// Only its script belongs in the workspace, never its Vuetify template.
const client = fileURLToPath(new URL('../identity.vue', import.meta.url))
export default defineConfig({
  base: '/desk-assets/',
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  define: { __HOTEL_DIRECTORY__: 'window.hotelDirectory' },
  plugins: [
    vue(),
    tailwindcss(),
    {
      name: 'identity-client',
      resolveId(id) {
        if (id === 'virtual:identity') return '\0virtual:identity'
      },
      load(id) {
        if (id !== '\0virtual:identity') return
        this.addWatchFile(client)
        return parse(readFileSync(client, 'utf8')).descriptor.script.content
      },
    },
  ],
})
