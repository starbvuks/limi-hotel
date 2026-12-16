<script setup>
import { computed, reactive, ref } from 'vue'
import { Check, Settings2, Send, Workflow, ArrowRight, LoaderCircle } from '@lucide/vue'
import { Button } from '@/ui/button'
import { Input } from '@/ui/input'
import { Textarea } from '@/ui/textarea'
import { NativeSelect } from '@/ui/native-select'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogTrigger,
} from '@/ui/dialog'
import Board from './Board.vue'

const props = defineProps({ site: Object, desk: Object, guest: Object, staff: Object, busy: Boolean })
const emit = defineEmits(['run'])
const { site, desk: d, guest: g, staff: s } = props
const form = reactive({
  deskUser: '',
  deskName: '',
  guestName: '',
  guestUser: '',
  staffName: '',
  staffUser: '',
  room: '',
  profile: '',
  ...site.example,
})
const editing = ref(false)
const pending = ref('')
const grant = computed(() => s.grants.find((x) => x.id === site.id))
const member = computed(() =>
  d.desk?.staff.find((x) => x.username === (grant.value?.person.username || form.staffUser)),
)
const stay = computed(() => d.desk?.stays.find((x) => x.id === g.person?.stay))
const profile = computed(() =>
  d.desk?.staff_profiles.find((x) => x.id === (member.value?.profile || form.profile)),
)
const confirm = ref(null)
const error = computed(() => d.error || g.error)
const ready = computed(() => !!d.desk && !!grant.value && !!g.person)
function run(step, task) {
  emit('run', async () => {
    pending.value = step
    try {
      await task()
    } finally {
      pending.value = ''
    }
  })
}
async function deskLogin() {
  if (!form.deskUser || (d.needsSetup && !form.deskName)) {
    editing.value = true
    return
  }
  d.setupName = form.deskName
  await d.enter(form.deskUser, '', d.needsSetup)
}
async function staffLogin() {
  if (!form.staffUser || (!member.value?.registered && (!form.staffName || !profile.value))) {
    editing.value = true
    return
  }
  try {
    if (!member.value?.registered) {
      d.staffName = form.staffName
      d.staffUser = form.staffUser
      d.profile = form.profile
      await d.inviteStaff()
      if (d.error || !d.invite) return
    }
    if (s.person) {
      s.linkUser = form.staffUser
      s.linkSite = site.id
      s.linkUrl = d.inviteLink
      await s.connect()
    } else {
      s.current = site
      await s.enter(form.staffUser, d.invite?.code)
    }
  } finally {
    d.invite = null
    s.linkUrl = ''
  }
}
async function guestLogin() {
  if (!form.guestUser || !form.guestName || !d.desk.rooms.includes(form.room)) {
    editing.value = true
    return
  }
  d.guestUser = form.guestUser
  d.guestName = form.guestName
  d.room = form.room
  if (d.selectedStay) {
    confirm.value = { type: 'admit', target: d.selectedStay }
    return
  }
  await admit()
}
async function admit() {
  try {
    await d.inviteGuest()
    if (d.error) return
    await g.enter(form.guestUser, d.invite?.code)
    if (g.person) g.message = form.request || ''
  } finally {
    d.invite = null
  }
}
async function confirmAction() {
  const { target, type } = confirm.value
  confirm.value = null
  if (type === 'admit') {
    if (target.id !== d.selectedStay?.id) {
      d.error = 'The stay changed. Check the room and try again.'
      return
    }
    await admit()
  } else if (type === 'checkout' && target.id === stay.value?.id) {
    await d.checkout(target)
    if (!d.error) g.clearSession()
  } else if (type === 'revoke' && target.username === member.value?.username) {
    await d.revokeStaff(target)
    await s.refresh()
  }
}
const steps = computed(() => [
  {
    name: 'Front desk',
    detail: d.person?.display_name || form.deskUser,
    done: !!d.desk,
    action: d.person ? 'Retry' : d.needsSetup ? (d.setupInvite ? 'Retry setup' : 'Create desk') : 'Sign in',
    task: d.person ? () => d.refresh() : deskLogin,
  },
  {
    name: profile.value?.name || 'Staff',
    detail: grant.value?.person.display_name || form.staffName,
    done: !!grant.value,
    action: s.person ? 'Connect' : member.value?.registered ? 'Sign in' : 'Register staff',
    task: staffLogin,
  },
  {
    name: 'Guest',
    detail: g.person?.display_name || form.guestName,
    done: !!g.person,
    action: 'Check in',
    task: guestLogin,
  },
])
</script>
<template>
  <section class="bg-white rounded-2xl border shadow-xs overflow-hidden min-w-0" :aria-label="site.label">
    <div class="relative bg-zinc-800 h-36">
      <img
        v-if="site.photo"
        :src="'/desk-assets/' + site.photo + '.jpg'"
        class="absolute size-full object-cover"
        alt=""
        @error="$event.target.hidden = true"
      />
      <div
        class="absolute inset-0 bg-linear-to-t from-black/90 via-black/25 to-black/10 p-5 flex items-end justify-between text-white"
      >
        <div>
          <div class="font-medium text-xs tracking-widest uppercase text-white/90">
            {{ g.person?.room || form.room ? 'Room ' + (g.person?.room || form.room) : 'Choose a room' }}
          </div>
          <h2 class="text-2xl mt-1">{{ site.label }}</h2>
        </div>
        <Dialog v-if="!ready" v-model:open="editing">
          <DialogTrigger as-child
            ><Button
              variant="secondary"
              size="icon"
              :disabled="busy"
              :aria-label="'Edit details for ' + site.label"
              ><Settings2 /></Button
          ></DialogTrigger>
          <DialogContent class="max-h-[90svh] overflow-auto">
            <DialogHeader
              ><DialogTitle>{{ site.label }}</DialogTitle
              ><DialogDescription
                >Use test accounts. Choose the existing username if you already have a
                passkey.</DialogDescription
              ></DialogHeader
            >
            <fieldset v-if="!d.person" class="grid gap-2" :disabled="!!d.setupInvite">
              <label>Desk username<Input v-model.trim="form.deskUser" /></label>
              <label v-if="d.needsSetup">Desk name<Input v-model.trim="form.deskName" /></label>
            </fieldset>
            <fieldset v-if="!grant" class="grid gap-2">
              <label>Staff username<Input v-model.trim="form.staffUser" /></label>
              <label>Staff name<Input v-model.trim="form.staffName" /></label>
              <label v-if="d.desk"
                >Shift profile<NativeSelect v-model="form.profile"
                  ><option value="" disabled>Select a profile</option>
                  <option v-for="p in d.desk.staff_profiles" :key="p.id" :value="p.id">
                    {{ p.name }}
                  </option></NativeSelect
                ></label
              >
            </fieldset>
            <fieldset v-if="!g.person" class="grid gap-2">
              <label>Guest username<Input v-model.trim="form.guestUser" /></label>
              <label>Guest name<Input v-model.trim="form.guestName" /></label>
              <label v-if="d.desk"
                >Room<NativeSelect v-model="form.room"
                  ><option value="" disabled>Select a room</option>
                  <option v-for="room in d.desk.rooms" :key="room" :value="room">
                    {{ room }}
                  </option></NativeSelect
                ></label
              >
            </fieldset>
            <Button @click="editing = false">Done</Button>
          </DialogContent>
        </Dialog>
      </div>
    </div>
    <div class="px-5 divide-y">
      <div v-for="(step, i) in steps" :key="i" class="flex gap-3 items-center py-4">
        <span
          class="rounded-full size-7 shrink-0 grid place-items-center text-xs font-semibold"
          :class="step.done ? 'bg-emerald-50 text-emerald-800' : 'bg-muted text-zinc-600'"
          ><Check v-if="step.done" class="size-4" /><template v-else>{{ i + 1 }}</template></span
        >
        <div class="min-w-0 flex-1">
          <b class="font-semibold">{{ step.name }}</b>
          <p class="text-xs truncate">{{ step.detail || 'Choose an account' }}</p>
        </div>
        <Button
          v-if="!step.done"
          size="sm"
          :variant="i === steps.findIndex((x) => !x.done) ? 'default' : 'outline'"
          :disabled="busy || d.starting || (i > 0 && !d.desk)"
          @click="run(step.name, step.task)"
        >
          <LoaderCircle v-if="pending === step.name || (!i && d.starting)" class="animate-spin" />{{
            !i && d.starting ? 'Connecting' : step.action
          }}<ArrowRight v-if="!i && !d.starting" />
        </Button>
        <Dialog v-else-if="i === 0">
          <DialogTrigger as-child
            ><Button size="sm" variant="outline"><Workflow /> Task board</Button></DialogTrigger
          >
          <DialogContent class="sm:max-w-6xl max-h-[90svh] overflow-auto">
            <DialogHeader
              ><DialogTitle>{{ site.label }} · Task board</DialogTitle
              ><DialogDescription
                >Live requests and reviewer decisions for this property.</DialogDescription
              ></DialogHeader
            >
            <Board v-if="d.desk" :lanes="d.lanes" :rooms="d.desk.rooms" v-model="d.boardRoom" />
          </DialogContent>
        </Dialog>
        <Button
          v-else-if="i === 1 && member"
          size="sm"
          variant="ghost"
          :disabled="busy"
          @click="confirm = { type: 'revoke', target: member }"
          >Revoke</Button
        >
        <Button
          v-else-if="i === 2 && stay"
          size="sm"
          variant="ghost"
          :disabled="busy"
          @click="confirm = { type: 'checkout', target: stay }"
          >Check out</Button
        >
      </div>
    </div>
    <Dialog :open="!!confirm" @update:open="!$event && (confirm = null)">
      <DialogContent v-if="confirm">
        <DialogHeader
          ><DialogTitle
            >{{ site.label }} ·
            {{
              confirm.type === 'admit'
                ? 'Room ' + confirm.target.room
                : confirm.type === 'checkout'
                  ? 'Check out room ' + confirm.target.room + '?'
                  : 'Revoke ' + confirm.target.display_name + '?'
            }}</DialogTitle
          >
          <DialogDescription>{{
            confirm.type === 'admit'
              ? 'This room has an active stay. Add ' +
                form.guestName +
                ' to that stay or resume their access?'
              : confirm.type === 'checkout'
                ? 'This closes the entire stay and ends access for every guest in the room.'
                : 'This permanently revokes this username here and returns active claims to the queue. Other hotels keep their own grants.'
          }}</DialogDescription></DialogHeader
        >
        <div class="flex justify-end gap-3">
          <Button variant="outline" @click="confirm = null">Cancel</Button
          ><Button
            :variant="confirm.type === 'admit' ? 'default' : 'destructive'"
            :disabled="busy"
            @click="run('confirm', confirmAction)"
            >Confirm</Button
          >
        </div>
      </DialogContent>
    </Dialog>
    <p v-if="error" role="alert" class="px-5 py-3 text-red-700">{{ error }}</p>
    <form
      v-if="g.person"
      @submit.prevent="run('send', () => g.submitRequest())"
      class="border-t bg-zinc-50/60 p-5 grid gap-3"
    >
      <label class="font-semibold"
        >Guest request<Textarea
          v-model="g.message"
          required
          maxlength="500"
          rows="2"
          placeholder="What would you like?"
          class="mt-2 bg-white"
          :disabled="busy"
      /></label>
      <Button :disabled="busy || !g.message.trim()"><Send />Send request</Button>
      <div aria-live="polite" class="space-y-2">
        <div
          v-for="item in g.cases.slice().reverse()"
          :key="item.id"
          class="bg-white border rounded-lg p-3 break-words"
        >
          <div class="text-sm font-medium">{{ item.request }}</div>
          <p class="text-xs mt-1" :class="item.status === 'completed' ? 'text-emerald-700' : 'text-blue-700'">
            {{ g.caseLabel(item) }}
          </p>
        </div>
      </div>
    </form>
    <p v-else class="border-t text-xs bg-zinc-50/70 px-5 py-4">
      {{
        !d.desk
          ? 'Approve the desk passkey to get started.'
          : !grant
            ? 'Connect staff to receive work from this hotel.'
            : 'Check in to send a guest request here.'
      }}
    </p>
  </section>
</template>
