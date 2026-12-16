import './style.css'
import { createApp } from 'vue'
import App from './App.vue'
const encoded = document.querySelector('meta[name="hotel-directory"]').content
window.hotelDirectory = JSON.parse(
  new TextDecoder().decode(Uint8Array.from(atob(encoded), (c) => c.charCodeAt(0))),
)
createApp(App).mount('#app')
