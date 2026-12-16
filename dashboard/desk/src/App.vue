<script>
import identity from 'virtual:identity'
export default {
  mixins: [identity],
  data() {
    return { linkOpened: !!new URLSearchParams(location.hash.slice(1)).get('invitation'), invitationType: '' }
  },
  computed: {
    client() {
      return this
    },
    siteNumber() {
      return this.directory.findIndex((site) => site.id === this.current.id) + 1
    },
    operator() {
      return this.person?.role === 'operator'
    },
    isStaff() {
      return this.person?.role === 'staff'
    },
    steps() {
      if (!this.operator || !this.desk || !this.current.example) return []
      return [
        ['staff', 'Staff registered', this.desk.staff.some((member) => member.registered)],
        ['stays', 'Guest checked in', this.desk.stays.length > 0],
        ['board', 'Request received', this.board.length > 0],
      ]
    },
    staffView() {
      return this.deskView === 'staff'
    },
    title() {
      if (!this.person) return this.current.label
      if (this.isStaff) return 'My queue'
      if (!this.operator) return 'Guest services'
      return { staff: 'Staff', stays: 'Stays', board: 'Task board', workflow: 'Agents & workflows' }[
        this.deskView
      ]
    },
  },
  watch: {
    title: {
      immediate: true,
      handler(value) {
        document.title = value + (this.person && !this.isStaff ? ' · ' + this.current.label : '') + ' · LIMI'
      },
    },
    person(value) {
      if (!value) {
        this.linkOpened = false
        this.boardRoom = null
        this.invitationType = ''
        this.username = ''
      } else if (this.operator) this.deskView = 'staff'
    },
  },
  methods: {
    fillExample(mode) {
      const example = this.current.example
      if (mode === 'setup') {
        this.setupName = example.deskName
        this.username = example.deskUser
      } else if (mode === 'staff') {
        this.staffName = example.staffName
        this.staffUser = example.staffUser
        this.profile = example.profile
      } else {
        this.guestName = example.guestName
        this.guestUser = example.guestUser
        this.room = example.room
      }
    },
    dismissInvitation() {
      this.invite = null
      this.notice = ''
    },
    openView(key) {
      this.deskView = key
      this.confirmStaff = this.confirmCheckout = null
      this.notice = ''
    },
    async issueInvitation() {
      this.invitationType = this.deskView
      if (this.staffView) await this.inviteStaff()
      else await this.inviteGuest()
    },
    onVisibility() {
      if (this.isStaff) return identity.methods.onVisibility.call(this)
      if (!document.hidden && this.person)
        this.refresh().catch((err) => {
          this.error = err.message
        })
    },
  },
}
</script>
<script setup>
import {
  BellRing,
  ArrowUpRight,
  Copy,
  LogOut,
  X,
  CheckCircle2,
  Clock3,
  Send,
  Building2,
  Plus,
} from '@lucide/vue'
import { Button } from '@/ui/button'
import { Card, CardContent } from '@/ui/card'
import { Input } from '@/ui/input'
import { NativeSelect } from '@/ui/native-select'
import { Textarea } from '@/ui/textarea'
import { Label } from '@/ui/label'
import { Badge } from '@/ui/badge'
import {
  Sidebar,
  SidebarProvider,
  SidebarHeader,
  SidebarContent,
  SidebarGroup,
  SidebarMenu,
  SidebarMenuItem,
  SidebarMenuButton,
  SidebarInset,
  SidebarTrigger,
  SidebarGroupLabel,
  SidebarFooter,
} from '@/ui/sidebar'
import Access from './Access.vue'
import Guide from './Guide.vue'
import Board from './Board.vue'
import Queue from './Queue.vue'
import DeskMenu from './DeskMenu.vue'
const repo = 'https://github.com/starbvuks/limi-hotel'
</script>
<template>
  <Access v-if="!person" :desk="client" />
  <SidebarProvider v-else>
    <Sidebar v-if="operator">
      <SidebarHeader class="p-5">
        <div class="flex items-center gap-3">
          <span class="grid size-9 place-items-center rounded-lg bg-black text-white"
            ><BellRing class="size-5"
          /></span>
          <div>
            <b>{{ current.label }}</b>
            <p class="text-xs">LIMI · Front desk</p>
          </div>
        </div>
      </SidebarHeader>
      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel>Workspace</SidebarGroupLabel>
          <DeskMenu :view="deskView" :requests="board.length" @choose="openView" />
        </SidebarGroup>
        <SidebarGroup v-if="directory.length > 1">
          <SidebarGroupLabel>Open another hotel</SidebarGroupLabel>
          <SidebarMenu
            ><SidebarMenuItem v-for="site in directory.filter((s) => s.id !== current.id)" :key="site.id">
              <SidebarMenuButton as-child
                ><a :href="'?property=' + site.id" target="_blank" rel="noopener noreferrer"
                  ><Building2 />{{ site.label }}<ArrowUpRight class="ml-auto" /></a
              ></SidebarMenuButton> </SidebarMenuItem
          ></SidebarMenu>
        </SidebarGroup>
      </SidebarContent>
      <SidebarFooter class="border-t p-5"
        ><b>{{ person.display_name }}</b>
        <p class="text-xs">{{ person.username }}</p></SidebarFooter
      >
    </Sidebar>
    <SidebarInset class="min-w-0">
      <header class="h-16 flex items-center gap-2 border-b px-3 sm:px-6">
        <SidebarTrigger v-if="operator" />
        <BellRing v-else class="size-5" />
        <span class="font-medium truncate">{{ isStaff ? 'LIMI Hotels' : current.label }}</span>
        <div class="ml-auto"><Guide :sites="directory" /></div>
        <Button size="sm" variant="outline" :disabled="busy" @click="signOut"
          ><LogOut /><span class="hidden sm:inline">Sign out</span
          ><span class="sr-only sm:hidden">Sign out</span></Button
        >
      </header>
      <div
        class="mx-auto grid w-full gap-6 px-5 py-7 sm:p-9"
        :class="operator ? 'max-w-7xl' : isStaff ? 'max-w-5xl' : 'max-w-2xl'"
      >
        <div
          v-if="person.role === 'guest' && current.photo"
          class="relative overflow-hidden rounded-2xl bg-slate-800 h-40"
        >
          <img
            class="absolute inset-0 object-cover w-full h-full"
            :src="'/desk-assets/' + current.photo + '.jpg'"
            alt=""
            @error="$event.target.hidden = true"
          />
          <div
            class="absolute inset-0 flex items-end bg-linear-to-t from-black/80 to-transparent p-6 text-white text-xl font-medium"
          >
            {{ current.label }}
          </div>
        </div>
        <div class="flex justify-between items-center flex-wrap gap-2">
          <div>
            <p v-if="!operator" class="text-sm mb-1">
              {{ person.display_name }}{{ person.room ? ' · Room ' + person.room : '' }}
            </p>
            <h1>{{ title }}</h1>
          </div>
          <button
            class="text-xs text-muted-foreground flex gap-1.5 items-center hover:underline"
            @click="act(refresh)"
            :disabled="busy"
          >
            <Clock3 class="size-3.5" /> {{ busy ? 'Updating…' : 'Refresh now' }}
          </button>
        </div>
        <div
          v-if="error"
          role="alert"
          class="rounded-lg bg-red-50 text-red-800 p-3 flex items-center justify-between"
        >
          {{ error
          }}<Button size="icon" variant="ghost" aria-label="Dismiss error" @click="error = ''"><X /></Button>
        </div>
        <div
          v-if="notice && (!invite || notice.includes('copied'))"
          role="status"
          class="rounded-lg bg-blue-50 text-blue-900 p-3 flex items-center justify-between"
        >
          {{ notice
          }}<Button size="icon" variant="ghost" aria-label="Dismiss" @click="notice = ''"><X /></Button>
        </div>
        <template v-if="operator">
          <nav v-if="steps.length" aria-label="Rehearsal progress" class="flex flex-wrap gap-2">
            <button
              v-for="([key, label, done], index) in steps"
              :key="key"
              @click="openView(key)"
              class="flex items-center gap-2 rounded-md border px-3 py-2 text-xs font-medium hover:bg-muted"
              :aria-label="label + (done ? ', done' : ', pending')"
            >
              <CheckCircle2 v-if="done" class="size-4 text-emerald-700" />
              <span v-else class="rounded-full bg-zinc-100 grid size-5 place-items-center">{{
                index + 1
              }}</span>
              {{ label }}
            </button>
          </nav>
          <Card v-if="invite" class="bg-blue-50 border-blue-100 shadow-none">
            <CardContent class="grid gap-3">
              <div class="flex gap-2 items-center justify-between">
                <h2>Invitation for {{ invite.username }}</h2>
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label="Dismiss invitation"
                  @click="dismissInvitation"
                  ><X
                /></Button>
              </div>
              <p v-if="invitationType === 'staff' && directory.length > 1">
                First hotel? Open registration. Already registered at another hotel? Copy this link and paste
                it into <b>Connect hotel</b> in the staff tab.
              </p>
              <p v-else>Open registration in a separate tab for this person. This link works once.</p>
              <div class="flex gap-2 flex-wrap">
                <Button as-child
                  ><a :href="inviteLink" target="_blank" rel="noopener noreferrer"
                    >Open registration <ArrowUpRight /></a
                ></Button>
                <Button variant="outline" @click="copyInvite"><Copy /> Copy invitation</Button>
              </div>
            </CardContent>
          </Card>
          <template v-if="desk">
            <div v-if="staffView || deskView === 'stays'" class="grid gap-6 lg:grid-cols-2 items-start">
              <Card
                ><CardContent>
                  <form class="grid gap-5" @submit.prevent="issueInvitation">
                    <div class="flex items-center justify-between gap-2">
                      <h2>{{ staffView ? 'Invite staff' : 'Check in a guest' }}</h2>
                      <Button
                        type="button"
                        size="sm"
                        variant="link"
                        class="text-blue-700"
                        v-if="current.example"
                        @click="fillExample(deskView)"
                        >Fill example</Button
                      >
                    </div>
                    <template v-if="staffView">
                      <div class="grid gap-2">
                        <Label for="profile">Shift and service</Label
                        ><NativeSelect id="profile" v-model="profile" required
                          ><option disabled value="">Select a profile</option>
                          <option v-for="p in desk.staff_profiles" :key="p.id" :value="p.id">
                            {{ p.name }}
                          </option></NativeSelect
                        >
                      </div>
                      <div class="grid gap-2">
                        <Label for="staffname">Staff name</Label
                        ><Input id="staffname" v-model="staffName" required maxlength="80" />
                      </div>
                      <div class="grid gap-2">
                        <Label for="staffuser">Username</Label
                        ><Input
                          id="staffuser"
                          v-model="staffUser"
                          required
                          minlength="3"
                          maxlength="40"
                          autocapitalize="none"
                        />
                      </div>
                    </template>
                    <template v-else>
                      <div class="grid gap-2">
                        <Label for="room">Room</Label
                        ><NativeSelect id="room" v-model="room" required
                          ><option disabled value="">Select a room</option>
                          <option v-for="id in desk.rooms" :key="id" :value="id">
                            {{ id }}
                          </option></NativeSelect
                        >
                        <p v-if="selectedStay" class="text-xs">Adds this guest to the current stay.</p>
                      </div>
                      <div class="grid gap-2">
                        <Label for="guestname">Guest name</Label
                        ><Input id="guestname" v-model="guestName" required maxlength="80" />
                      </div>
                      <div class="grid gap-2">
                        <Label for="guestuser">Username</Label
                        ><Input
                          id="guestuser"
                          v-model="guestUser"
                          required
                          minlength="3"
                          maxlength="40"
                          autocapitalize="none"
                        />
                      </div>
                    </template>
                    <Button class="h-10" :disabled="busy || (staffView ? !profile : !room)"
                      ><Plus />{{
                        staffView ? 'Invite staff' : selectedStay ? 'Add guest' : 'Check in guest'
                      }}</Button
                    >
                  </form>
                </CardContent></Card
              >
              <section class="grid gap-3">
                <h2>
                  {{ staffView ? 'Staff access' : 'Active stays' }}
                  <Badge variant="secondary">{{ (staffView ? desk.staff : desk.stays).length }}</Badge>
                </h2>
                <template v-if="staffView">
                  <p v-if="!desk.staff.length">
                    Invite someone to cover a shift. They’ll receive work for the services and floors in their
                    profile.
                  </p>
                  <div v-for="member in desk.staff" :key="member.username" class="border-b pb-3">
                    <div class="flex gap-2 justify-between items-center">
                      <div>
                        <b>{{ member.display_name }}</b>
                        <p class="text-xs">
                          {{ member.username }} ·
                          {{ member.registered ? 'Registered' : 'Pending invitation' }}
                        </p>
                      </div>
                      <Button variant="outline" size="sm" @click="confirmStaff = member.username"
                        >Revoke access</Button
                      >
                    </div>
                    <div v-if="confirmStaff === member.username" class="mt-3 space-y-2">
                      <p>End access to {{ current.label }} and return open claims to the queue?</p>
                      <Button variant="destructive" :disabled="busy" @click="revokeStaff(member)"
                        >Confirm revoke</Button
                      ><Button variant="ghost" @click="confirmStaff = null">Cancel</Button>
                    </div>
                  </div>
                </template>
                <template v-else>
                  <p v-if="!desk.stays.length">Check in a guest to open their room’s service workspace.</p>
                  <div v-for="stay in desk.stays" :key="stay.id" class="border-b pb-3">
                    <div class="flex gap-2 items-center justify-between">
                      <div>
                        <b>Room {{ stay.room }}</b>
                        <p>{{ stay.occupants }} {{ stay.occupants === 1 ? 'guest' : 'guests' }}</p>
                      </div>
                      <Button variant="outline" size="sm" @click="confirmCheckout = stay.id"
                        >Check out</Button
                      >
                    </div>
                    <div v-if="confirmCheckout === stay.id" class="mt-3 space-y-2">
                      <p>Close this stay and revoke all guest access for this room?</p>
                      <Button variant="destructive" :disabled="busy" @click="checkout(stay)"
                        >Confirm checkout</Button
                      ><Button variant="ghost" @click="confirmCheckout = null">Cancel</Button>
                    </div>
                  </div>
                </template>
              </section>
            </div>
            <Board v-else-if="deskView === 'board'" v-model="boardRoom" :lanes="lanes" :rooms="desk.rooms" />
            <template v-else>
              <section class="divide-y">
                <div v-for="(role, key) in workflowRoles" :key="key" class="py-4">
                  <h2 class="text-base">
                    {{ role.label }} <Badge variant="secondary">{{ role.kind }}</Badge>
                  </h2>
                  <p>{{ role.scope }}</p>
                </div>
              </section>
              <div class="flex flex-wrap gap-2">
                <Button
                  v-for="[label, path] in [
                    ['Repository', ''],
                    ['GitHub Actions', '/actions'],
                    ['Project fields', '/blob/main/config/project.json'],
                  ]"
                  :key="label"
                  as-child
                  variant="outline"
                  ><a :href="repo + path" target="_blank" rel="noopener noreferrer"
                    >{{ label }} <ArrowUpRight /></a
                ></Button>
              </div>
            </template>
          </template>
        </template>
        <Queue v-else-if="isStaff" :client="client" />
        <template v-else-if="person.role === 'guest'">
          <Card
            ><CardContent
              ><form @submit.prevent="submitRequest" class="grid gap-4">
                <Label for="message" class="text-base">How can we help?</Label>
                <p class="text-xs">Use test requests only. The reviewer sends your message to OpenAI.</p>
                <Textarea
                  id="message"
                  v-model="message"
                  required
                  maxlength="500"
                  rows="4"
                  placeholder="Write a request for your hotel…"
                />
                <div class="flex flex-wrap gap-2 items-center justify-between">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    v-if="current.example?.request"
                    @click="message = current.example.request"
                    >Fill example request</Button
                  >
                  <Button :disabled="busy || !message.trim()"><Send />Send request</Button>
                </div>
              </form></CardContent
            ></Card
          >
          <section aria-live="polite" class="space-y-4">
            <h2>Your requests</h2>
            <p v-if="!cases.length">Your updates will appear here automatically.</p>
            <div v-for="item in cases.slice().reverse()" :key="item.id" class="flex gap-3 border-b pb-4">
              <CheckCircle2
                v-if="item.status === 'completed'"
                class="size-5 shrink-0 text-emerald-700"
              /><Clock3 v-else class="size-5 shrink-0 text-blue-600" />
              <div class="min-w-0 break-words">
                <b>{{ item.request }}</b>
                <p>{{ caseLabel(item) }}</p>
              </div>
            </div>
          </section>
        </template>
      </div>
    </SidebarInset>
  </SidebarProvider>
</template>
