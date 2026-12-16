<script setup>
import { computed, ref } from 'vue'
import { ArrowUpRight, ChevronRight, Circle, CircleCheck, CircleDashed, CircleDot } from '@lucide/vue'
import { Badge } from '@/ui/badge'
import { NativeSelect } from '@/ui/native-select'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/ui/dialog'
const props = defineProps({ lanes: Array, rooms: Array })
const room = defineModel()
const selected = ref(null)
const active = computed(() => props.lanes.flatMap((l) => l.items).find((x) => x.id === selected.value))
const icons = [CircleDashed, Circle, CircleDot, CircleCheck]
</script>
<template>
  <div class="flex justify-between gap-3 items-center flex-wrap">
    <p>Select a request to inspect its reviewer, tools and outcome.</p>
    <NativeSelect aria-label="Filter requests by room" v-model="room"
      ><option value="">All rooms</option>
      <option v-for="id in rooms" :key="id" :value="id">Room {{ id }}</option></NativeSelect
    >
  </div>
  <div class="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
    <section v-for="(lane, i) in lanes" :key="lane.name" class="bg-zinc-50 rounded-xl p-3 space-y-3 min-h-40">
      <h2 class="flex items-center gap-2 text-sm px-1">
        <component
          :is="icons[i]"
          class="size-4"
          :class="['text-zinc-500', 'text-amber-600', 'text-blue-600', 'text-emerald-600'][i]"
        />{{ lane.name }} <Badge variant="outline" class="ml-auto">{{ lane.items.length }}</Badge>
      </h2>
      <p v-if="!lane.items.length" class="text-xs p-4 text-center">No requests</p>
      <button
        v-for="item in lane.items"
        :key="item.id"
        @click="selected = item.id"
        class="block w-full text-left rounded-lg border bg-white p-4 space-y-2 shadow-xs hover:border-zinc-400"
      >
        <span class="flex items-center font-semibold"
          >Room {{ item.room }} <ChevronRight class="size-4 ml-auto"
        /></span>
        <span class="block text-sm break-words">{{ item.queue || item.service || 'Guest request' }}</span>
        <span class="block text-xs text-muted-foreground break-words"
          >{{ item.trace?.selected?.tool || item.trace?.issue || item.status }} ·
          {{ item.id.slice(0, 8) }}</span
        >
        <Badge v-if="item.overdue" variant="destructive">Overdue</Badge>
      </button>
    </section>
  </div>
  <Dialog :open="!!active" @update:open="!$event && (selected = null)">
    <DialogContent v-if="active" class="max-h-[90svh] overflow-y-auto">
      <DialogHeader
        ><DialogTitle>Room {{ active.room }} · {{ active.queue || 'Request' }}</DialogTitle
        ><DialogDescription
          >Request {{ active.id.slice(0, 8) }} · {{ active.status }}</DialogDescription
        ></DialogHeader
      >
      <div class="space-y-5 break-words">
        <div>
          <b>Reviewer</b>
          <p>{{ active.trace?.model || (active.trace ? 'Policy fallback' : 'Waiting for review') }}</p>
        </div>
        <div v-for="entry in active.trace?.offered" :key="entry.tool">
          <b>Offered · {{ entry.tool }}</b>
          <p>{{ entry.choices.join(', ') }}</p>
        </div>
        <div v-if="active.trace?.selected" class="rounded-xl bg-blue-50 p-4">
          <b class="flex items-center gap-2"
            ><ArrowUpRight class="size-4" /> Selected · {{ active.trace.selected.tool }}</b
          >
          <p>{{ active.trace.selected.argument }} = {{ active.trace.selected.value }}</p>
        </div>
        <p v-if="active.trace?.service_rule || active.trace?.issue">
          {{ active.trace.service_rule || active.trace.issue }}
        </p>
        <div>
          <b>Outcome</b>
          <p>{{ active.delivery || (active.answered ? 'Guest response saved' : active.status) }}</p>
        </div>
      </div>
    </DialogContent>
  </Dialog>
</template>
