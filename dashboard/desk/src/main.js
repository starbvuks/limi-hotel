import './style.css'
import { createApp } from 'vue'
import App from './App.vue'
import Rehearsal from './Rehearsal.vue'
const encoded = document.querySelector('meta[name="hotel-directory"]').content
window.hotelDirectory = JSON.parse(
  new TextDecoder().decode(Uint8Array.from(atob(encoded), (c) => c.charCodeAt(0))),
)
// An invitation always belongs to exactly one standalone session.
const params = new URLSearchParams(location.search)
const together = !location.hash && (params.has('rehearsal') || !params.has('property'))
createApp(together ? Rehearsal : App).mount('#app')
