<script setup>
import { computed, ref, shallowReactive, shallowRef } from 'vue'
import { BellRing, LogOut, Inbox, ArrowRight, ListChecks } from '@lucide/vue'
import { Button } from '@/ui/button'
import { Badge } from '@/ui/badge'
import Session from './RehearsalSession'
import HotelLane from './HotelLane.vue'
import Queue from './Queue.vue'

const queue = ref(null)
const sites = window.hotelDirectory
const desks = shallowReactive({})
const guests = shallowReactive({})
const staff = shallowRef(null)
const clients = computed(() =>
  [...Object.values(desks), ...Object.values(guests), staff.value].filter(Boolean),
)
const working = ref(false)
const busy = computed(() => working.value || clients.value.some((c) => c.busy))
const openCount = computed(
  () => staff.value?.grants.reduce((total, grant) => total + grant.cards.length, 0) || 0,
)
const signedIn = computed(() => clients.value.some((c) => c.person))
const notice = ref('')

// Each passkey ceremony must finish before the next one starts.
async function run(task) {
  if (busy.value) return
  working.value = true
  notice.value = ''
  try {
    await task()
  } catch (err) {
    notice.value = err.message
  } finally {
    working.value = false
  }
}
async function signOut() {
  const active = clients.value.filter((c) => c.person)
  await Promise.all(active.map((c) => c.signOut()))
  const partial = active.some((c) => c.error || c.notice?.startsWith('Signed out locally'))
  notice.value = partial
    ? 'Signed out here. An unreachable session may last until expiry.'
    : 'Signed out. Stays and work are unchanged.'
}
</script>
<template>
  <Session v-if="sites.length" :site="sites[0]" kind="staff" @ready="staff = $event" />
  <template v-for="site in sites" :key="site.id">
    <Session :site="site" kind="operator" @ready="desks[site.id] = $event" />
    <Session :site="site" kind="guest" @ready="guests[site.id] = $event" />
  </template>
  <div class="min-h-svh bg-zinc-50">
    <header class="bg-white border-b">
      <div class="max-w-[1512px] mx-auto flex gap-3 items-center px-5 lg:px-5 xl:px-9 h-16">
        <span class="grid size-8 place-items-center bg-primary text-white rounded-lg"
          ><BellRing class="size-4"
        /></span>
        <b class="text-base tracking-tight">LIMI Hotels</b>
        <span class="hidden sm:inline text-zinc-300">/</span
        ><span class="hidden sm:inline text-muted-foreground">Rehearsal</span>
        <Button
          v-if="signedIn"
          size="sm"
          variant="outline"
          class="ml-auto"
          :disabled="busy"
          @click="run(signOut)"
          ><LogOut />Sign out all</Button
        >
        <Button v-else-if="sites.length" class="ml-auto" size="sm" variant="ghost" as-child
          ><a :href="'?property=' + sites[0].id">Single role <ArrowRight /></a
        ></Button>
      </div>
    </header>
    <main class="max-w-[1512px] mx-auto p-5 lg:p-5 xl:p-9 space-y-6">
      <div class="flex flex-wrap gap-4 items-end justify-between">
        <div class="space-y-1.5">
          <h1>Room service</h1>
          <p>Open each desk, connect the same staff passkey, then send a request from each room.</p>
        </div>
        <button @click="queue.scrollIntoView()" class="flex items-center gap-2 text-sm font-medium lg:hidden">
          <ListChecks /> Jump to queue ({{ openCount }})
        </button>
      </div>
      <p v-if="notice" role="status" class="border bg-white rounded-lg p-3">{{ notice }}</p>
      <div v-if="staff" class="grid gap-5 items-start lg:grid-cols-3">
        <div class="grid md:grid-cols-2 lg:col-span-2 gap-5 items-start">
          <template v-for="site in sites" :key="site.id">
            <HotelLane
              v-if="desks[site.id] && guests[site.id]"
              :site="site"
              :desk="desks[site.id]"
              :guest="guests[site.id]"
              :staff="staff"
              :busy="busy"
              @run="run"
            />
          </template>
        </div>
        <aside ref="queue" class="rounded-2xl bg-white border shadow-xs p-5 space-y-4 min-w-0">
          <div class="flex items-center justify-between">
            <h2>Shared staff queue</h2>
            <Badge variant="secondary">{{ openCount }} open</Badge>
          </div>
          <p v-if="staff.person" class="text-sm">
            {{ staff.person.display_name }} · {{ staff.grants.length }} of {{ sites.length }} hotels connected
          </p>
          <p v-if="staff.error" role="alert" class="text-red-700">{{ staff.error }}</p>
          <p v-else-if="staff.notice" role="status" class="text-emerald-800">{{ staff.notice }}</p>
          <fieldset v-if="staff.person" :disabled="working" class="min-w-0 space-y-4">
            <Queue :client="staff" embedded />
          </fieldset>
          <div v-else class="border-y py-10 text-center space-y-2">
            <span class="grid place-items-center size-11 rounded-xl bg-zinc-100 mx-auto mb-4"
              ><Inbox class="size-5"
            /></span>
            <b>Waiting for a staff connection</b>
            <p class="text-sm max-w-64 mx-auto">
              Connect staff at a hotel to see its assigned requests here.
            </p>
          </div>
          <div class="space-y-3 pt-1">
            <b class="text-xs uppercase tracking-widest text-zinc-500">How to follow a request</b>
            <p class="text-sm">
              <strong class="text-foreground">Review</strong> · Open the hotel’s task board to see what the
              reviewer chose and why.
            </p>
            <p class="text-sm">
              <strong class="text-foreground">Deliver</strong> · Claim the matching hotel and room, confirm
              delivery and complete the card. Watch the guest’s status change.
            </p>
          </div>
        </aside>
      </div>
      <p v-else-if="!sites.length">No hotels configured.</p>
      <p class="text-xs border-t pt-4">
        Trusted demo device only. All signed-in roles are visible here. Use test data only. The reviewer sends
        requests to OpenAI. Reloading requires fresh sign-ins.
      </p>
    </main>
  </div>
</template>
