<script setup>
import { Button } from '@/ui/button'
import { Badge } from '@/ui/badge'
import { Card, CardContent } from '@/ui/card'
import { Input } from '@/ui/input'
import { Label } from '@/ui/label'
import { NativeSelect } from '@/ui/native-select'
import { Clock3, Inbox, Plus, Unplug, Building2 } from '@lucide/vue'
const props = defineProps({ client: Object, embedded: Boolean })
const d = props.client
function reconnect() {
  d.linkUrl = ''
  d.connect()
}
function photo(id) {
  return d.directory.find((site) => site.id === id)?.photo
}
</script>
<template>
  <section class="flex flex-wrap items-center gap-2">
    <Button :variant="!d.siteFilter ? 'default' : 'outline'" @click="d.siteFilter = null">All hotels</Button>
    <Button
      v-for="grant in d.grants"
      :key="grant.id"
      :variant="d.siteFilter === grant.id ? 'default' : 'outline'"
      @click="d.siteFilter = grant.id"
    >
      {{ grant.label }} · {{ grant.cards.length }}
    </Button>
    <Button
      variant="outline"
      class="sm:ml-auto"
      v-if="!embedded && d.availableSites.length"
      @click="d.linking = !d.linking"
      ><Plus /> {{ d.linking ? 'Cancel' : 'Connect hotel' }}</Button
    >
  </section>
  <Card v-if="!embedded && d.linking && d.availableSites.length">
    <CardContent class="space-y-4">
      <h2>Connect with the same staff passkey</h2>
      <form @submit.prevent="d.connect()" class="grid gap-3">
        <Label for="link">Paste another hotel’s staff invitation here</Label>
        <Input
          type="password"
          id="link"
          v-model="d.linkUrl"
          autocomplete="off"
          required
          placeholder="Paste invitation link"
        />
        <Button class="w-fit" :disabled="d.busy || !d.linkUrl">Connect with invitation</Button>
      </form>
      <details class="border-t pt-4">
        <summary class="cursor-pointer font-medium">Already linked? Sign in again</summary>
        <form class="mt-3 flex flex-wrap gap-2" @submit.prevent="reconnect">
          <NativeSelect v-model="d.linkSite" aria-label="Hotel" required
            ><option value="" disabled>Choose hotel</option>
            <option v-for="site in d.availableSites" :key="site.id" :value="site.id">
              {{ site.label }}
            </option></NativeSelect
          >
          <Input class="max-w-xs" v-model="d.linkUser" aria-label="Username" required />
          <Button variant="outline" :disabled="d.busy">Sign in</Button>
        </form>
      </details>
    </CardContent>
  </Card>
  <details class="space-y-3" :open="d.grants.some((g) => g.problem || !g.coverage?.active)">
    <summary class="cursor-pointer text-sm font-medium text-muted-foreground">
      Shift coverage and connections · {{ d.grants.length }}
    </summary>
    <div v-for="grant in d.grants" :key="grant.id" class="flex items-center gap-3 border-b pb-2">
      <Building2 class="size-4 shrink-0" />
      <div>
        <b>{{ grant.label }}</b>
        <p class="text-xs" :class="grant.problem && 'text-red-700'">
          {{
            grant.problem ||
            (grant.coverage
              ? (grant.coverage.active ? 'On shift' : 'Off shift') +
                ' · Floors ' +
                grant.coverage.floors.join(', ')
              : 'Checking access…')
          }}
        </p>
      </div>
      <Button variant="ghost" size="sm" class="ml-auto" :disabled="d.busy" @click="d.disconnect(grant)"
        ><Unplug /> Disconnect</Button
      >
    </div>
  </details>
  <div
    v-if="!d.cards.length"
    class="grid justify-items-center text-center gap-2 p-10 rounded-xl border border-dashed"
  >
    <Inbox class="size-6 text-muted-foreground" />
    <h2>No work to show</h2>
    <p>Assigned requests appear here while you’re on shift. Check your connected hotels above.</p>
  </div>
  <div class="grid gap-4" :class="!embedded && 'lg:grid-cols-2'">
    <Card v-for="card in d.cards" :key="card.site + '/' + card.id" class="overflow-hidden pt-0 gap-0">
      <CardContent class="flex flex-col gap-4 h-full">
        <div v-if="embedded" class="flex flex-wrap justify-between gap-1 border-b pb-3 pt-5 font-semibold">
          <span>{{ card.label }}</span
          >Room {{ card.room }}
        </div>
        <div v-else class="relative -mx-6 h-32 overflow-hidden bg-slate-800">
          <img
            v-if="photo(card.site)"
            :src="'/desk-assets/' + photo(card.site) + '.jpg'"
            class="absolute h-full w-full object-cover"
            alt=""
            @error="$event.target.hidden = true"
          />
          <div
            class="absolute inset-0 flex flex-col justify-end items-start px-6 py-4 bg-linear-to-t from-black/85 via-black/45 to-transparent text-white"
          >
            <span class="text-sm font-medium">{{ card.label }}</span>
            <h2 class="text-2xl">Room {{ card.room }}</h2>
          </div>
        </div>
        <div class="flex gap-2 items-center flex-wrap">
          <Badge
            class="capitalize"
            :class="
              card.overdue
                ? 'bg-red-700 text-white'
                : card.status === 'claimed'
                  ? 'bg-blue-50 text-blue-800'
                  : 'bg-amber-50 text-amber-900'
            "
            >{{ card.overdue ? 'Overdue' : card.status }}</Badge
          >
          <p class="flex gap-1.5 items-center text-xs">
            <Clock3 class="size-3.5" />{{ card.queue }} · Due
            {{ new Date(card.due * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) }}
          </p>
        </div>
        <div class="text-base break-words whitespace-pre-line">{{ card.request }}</div>
        <div class="mt-auto space-y-3">
          <p v-if="!card.actions.length">Waiting for handoff acceptance.</p>
          <label
            v-if="card.completion && card.actions.includes('complete')"
            class="flex gap-2 items-start cursor-pointer"
          >
            <input
              type="checkbox"
              class="size-4 mt-0.5 shrink-0 accent-zinc-950"
              v-model="d.confirmed"
              :value="card.site + '/' + card.id"
            />{{ card.completion }}
          </label>
          <Button
            v-for="action in card.actions"
            :key="action"
            class="w-full capitalize"
            @click="d.updateWork(card, action)"
            :disabled="
              d.busy ||
              (action === 'complete' && !!card.completion && !d.confirmed.includes(card.site + '/' + card.id))
            "
            >{{ action }}</Button
          >
        </div>
      </CardContent>
    </Card>
  </div>
</template>
