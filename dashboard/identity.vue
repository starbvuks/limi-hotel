<template>
  <v-container class="py-2 py-md-6" style="max-width: 1320px">
  <div class="d-flex flex-column ga-5">
    <div v-if="directory.length && !person" class="d-flex flex-wrap align-center ga-2">
      <h2 class="text-subtitle-1 font-weight-bold mr-2">Property</h2>
      <v-btn v-for="site in directory" :key="site.id" :variant="site.id === current.id ? 'flat' : 'outlined'"
             color="primary" :disabled="busy" :href="'?property=' + site.id">{{ site.label }}</v-btn>
      <v-spacer />
      <v-btn :href="'?property=' + current.id" target="_blank" rel="noopener noreferrer" variant="text" append-icon="mdi-open-in-new">Open another desk</v-btn>
    </div>
    <v-expansion-panels v-if="directory.length > 1 && (!person || person.role === 'operator')" variant="accordion">
      <v-expansion-panel title="Try one staff member across properties">
        <v-expansion-panel-text>
          <ol class="pl-5">
            <li>Open each front desk in a separate tab and register a test operator at each property.</li>
            <li>Use Staff to invite the same person at both desks. Choose the service profile each property authorizes.</li>
            <li>Open registration for the first staff invitation. For every additional desk, copy the invite link and paste it into Connect property in the staff tab. Verify the same passkey.</li>
            <li>In Stays, admit a guest at each desk. Open their registrations and request a service. Follow dispatch in Task board.</li>
            <li>Claim both cards. Revoke access at one front desk and check that only the other property’s work remains.</li>
          </ol>
          <div class="d-flex flex-wrap ga-2 mt-3">
            <v-btn v-for="site in directory" :key="site.id" :href="'?property=' + site.id" target="_blank" rel="noopener noreferrer"
                   variant="tonal" append-icon="mdi-open-in-new">Open {{ site.label }}</v-btn>
          </div>
        </v-expansion-panel-text>
      </v-expansion-panel>
    </v-expansion-panels>
    <v-alert v-if="error" type="error" variant="tonal" role="alert">{{ error }}</v-alert>
    <v-alert v-if="notice" type="info" variant="tonal" role="status">{{ notice }}</v-alert>
    <v-row v-if="!person" class="align-stretch" no-gutters>
      <v-col cols="12" md="6">
        <v-sheet color="primary" rounded="xl" class="pa-6 pa-md-12 h-100 d-flex flex-column justify-space-between">
          <div>
            <v-icon icon="mdi-door-open" size="36" class="mb-6" />
            <h1 class="text-h3 font-weight-bold mb-4">LIMI Hotel</h1>
            <p class="text-h6 font-weight-regular">{{ current.label }} · Guest service, from arrival to checkout.</p>
          </div>
          <v-list bg-color="transparent" class="mt-6" density="compact">
            <v-list-item prepend-icon="mdi-bed-outline" title="Guest" subtitle="Request service and see its progress." />
            <v-list-item prepend-icon="mdi-bell-concierge-outline" title="Front desk" subtitle="Manage stays, access and live service." />
            <v-list-item prepend-icon="mdi-clipboard-check-outline" title="Staff" subtitle="Claim and complete work in your queue." />
          </v-list>
        </v-sheet>
      </v-col>
      <v-col cols="12" md="6" class="pa-5 pa-md-10">
        <v-progress-linear v-if="starting" indeterminate color="primary" aria-label="Checking desk setup" />
        <template v-else>
          <v-tabs v-model="accessMode" color="primary" class="mb-6" aria-label="Desk access">
            <v-tab v-if="needsSetup" value="setup">Set up desk</v-tab>
            <v-tab value="sign-in">Sign in</v-tab>
            <v-tab value="register">Use invitation</v-tab>
          </v-tabs>
          <v-form v-if="accessMode === 'setup' && needsSetup" @submit.prevent="authenticate(true, true)">
            <h2 class="text-h5 font-weight-bold mb-2">Create your front desk</h2>
            <p class="text-body-2 mb-6">Register the first operator for this local rehearsal. Use a test name and your device’s passkey.</p>
            <v-text-field v-model.trim="setupName" label="Display name" maxlength="80" variant="outlined" />
            <v-text-field v-model.trim="username" label="Username" autocomplete="username" maxlength="40" variant="outlined" />
            <v-btn type="submit" color="primary" size="large" block :loading="busy" :disabled="!username || !setupName">Create desk and passkey</v-btn>
          </v-form>
          <v-form v-else @submit.prevent="authenticate(accessMode === 'register')">
            <h2 class="text-h5 font-weight-bold mb-2">{{ accessMode === 'register' ? 'Activate your invitation' : 'Sign in to the hotel' }}</h2>
            <p class="text-body-2 mb-6">{{ accessMode === 'register' ? 'Use the one-time invitation from the front desk.' : 'Use the passkey you registered on this device or account.' }}</p>
            <v-text-field v-model.trim="username" label="Username" autocomplete="username" maxlength="40" variant="outlined" />
            <v-text-field v-if="accessMode === 'register'" v-model.trim="code" label="One-time registration code" type="password" autocomplete="off" variant="outlined" />
            <v-btn type="submit" color="primary" size="large" block :loading="busy" :disabled="!username || (accessMode === 'register' && !code)">
              {{ accessMode === 'register' ? 'Register passkey' : 'Sign in with passkey' }}
            </v-btn>
          </v-form>
        </template>
      </v-col>
    </v-row>
    <template v-else>
      <v-sheet color="primary" rounded="xl" class="pa-6 d-flex flex-wrap ga-4 align-center justify-space-between">
        <div>
          <p class="text-body-2 mb-1">{{ person.display_name }} · {{ person.role === 'staff' ? 'Staff workspace' : current.label }}</p>
          <h1 class="text-h4 font-weight-bold">{{ person.role === 'guest' ? 'Room ' + person.room : person.role === 'operator' ? 'Front desk' : 'Work queue' }}</h1>
        </div>
        <v-btn v-if="directory.length && person.role === 'operator'" href="?property=" target="_blank" rel="noopener noreferrer" variant="text" append-icon="mdi-open-in-new">Open another desk</v-btn>
        <v-btn :disabled="busy" variant="outlined" prepend-icon="mdi-logout" @click="signOut">Sign out</v-btn>
      </v-sheet>
      <template v-if="person.role === 'operator' && desk">
        <v-tabs v-model="deskView" color="primary" aria-label="Front desk views">
          <v-tab value="stays" prepend-icon="mdi-bed-outline">Stays</v-tab>
          <v-tab value="staff" prepend-icon="mdi-account-group-outline">Staff</v-tab>
          <v-tab value="board" prepend-icon="mdi-view-column-outline">Task board</v-tab>
          <v-tab value="workflow" prepend-icon="mdi-source-branch">Agents &amp; releases</v-tab>
        </v-tabs>
        <v-card v-if="invite" title="One-time invitation" variant="tonal" color="primary">
          <v-card-text>
            <p class="mb-3">For {{ invite.username }} at {{ current.label }}. It expires in 10 minutes.</p>
            <p v-if="directory.length > 1 && deskView === 'staff'" class="mb-3">Already registered elsewhere? Copy this link and use Connect property in the existing staff tab.</p>
            <div class="d-flex flex-wrap ga-2">
              <v-btn :href="inviteLink" target="_blank" rel="noopener noreferrer" variant="flat" color="primary">Open registration</v-btn>
              <v-btn variant="outlined" @click="copyInvite">Copy invite link</v-btn>
              <v-btn variant="text" @click="invite = null">Dismiss</v-btn>
            </div>
          </v-card-text>
        </v-card>
        <v-row v-if="deskView === 'stays'">
        <v-col cols="12" md="6">
        <v-card title="Guest registration" variant="outlined">
          <v-card-text>
            <v-form @submit.prevent="inviteGuest">
              <v-select v-model="room" label="Room" :items="desk.rooms" />
              <p v-if="selectedStay" class="mb-4">Add a guest to the active stay in room {{ room }}.</p>
              <p v-else-if="room" class="mb-4">Open a stay in room {{ room }} and register its first guest.</p>
              <v-text-field v-model.trim="guestName" label="Guest name" maxlength="80" />
              <v-text-field v-model.trim="guestUser" label="Guest username" maxlength="40" />
              <v-btn type="submit" color="primary" :disabled="busy || !room || !guestName || !guestUser">Admit guest</v-btn>
            </v-form>
          </v-card-text>
        </v-card>
        </v-col>
        <v-col cols="12" md="6">
        <v-card title="Active stays" variant="outlined">
          <v-list v-if="desk.stays.length">
            <v-list-item v-for="stay in desk.stays" :key="stay.id" :title="'Room ' + stay.room"
                         :subtitle="stay.occupants + (stay.occupants === 1 ? ' guest admitted' : ' guests admitted')">
              <template #append>
                <v-btn v-if="confirmCheckout !== stay.id" variant="text" @click="confirmCheckout = stay.id">Check out</v-btn>
                <v-btn v-else color="error" :disabled="busy" @click="checkout(stay)">Confirm checkout</v-btn>
              </template>
            </v-list-item>
          </v-list>
          <v-card-text v-else>No active stays.</v-card-text>
        </v-card>
        </v-col>
        </v-row>
        <v-card v-if="deskView === 'staff'" title="Staff access" variant="outlined">
          <v-card-text>
            <v-form @submit.prevent="inviteStaff">
              <v-text-field v-model.trim="staffName" label="Staff name" maxlength="80" />
              <v-text-field v-model.trim="staffUser" label="Staff username" maxlength="40" />
              <v-select v-model="profile" label="Shift and queue profile" :items="desk.staff_profiles" item-title="name" item-value="id" />
              <v-btn type="submit" color="primary" :disabled="busy || !profile || !staffName || !staffUser">Invite staff member</v-btn>
            </v-form>
          </v-card-text>
          <v-list v-if="desk.staff.length">
            <v-list-item v-for="staff in desk.staff" :key="staff.username" :title="staff.display_name"
                         :subtitle="staff.username + (staff.registered ? ' · Registered' : ' · Invitation pending')">
              <template #append>
                <v-btn v-if="confirmStaff !== staff.username" variant="text" @click="confirmStaff = staff.username">Revoke access</v-btn>
                <v-btn v-else color="error" :disabled="busy" @click="revokeStaff(staff)">Confirm revoke</v-btn>
              </template>
            </v-list-item>
          </v-list>
        </v-card>
        <template v-if="deskView === 'board'">
          <div class="d-flex flex-wrap align-center justify-space-between ga-3">
            <div>
              <h2 class="text-h5 font-weight-bold">Service activity</h2>
              <p class="text-body-2">The latest 100 requests, from intake to completion.</p>
            </div>
            <v-select v-model="boardRoom" label="Room filter" :items="desk.rooms" clearable density="compact" variant="outlined" hide-details class="flex-grow-0" style="min-width: 170px" />
          </div>
          <v-row>
            <v-col v-for="lane in lanes" :key="lane.name" cols="12" sm="6" lg="3">
              <v-sheet color="surface" rounded="lg" border class="pa-3 h-100">
                <div class="d-flex align-center justify-space-between mb-3">
                  <h3 class="text-subtitle-1 font-weight-bold">{{ lane.name }}</h3>
                  <v-chip size="small" :color="lane.color" variant="tonal">{{ lane.items.length }}</v-chip>
                </div>
                <p v-if="!lane.items.length" class="text-body-2 px-2 py-4">No requests</p>
                <v-expansion-panels v-else variant="accordion">
                  <v-expansion-panel v-for="item in lane.items" :key="item.id">
                    <v-expansion-panel-title>
                      <div class="text-left">
                        <div class="font-weight-medium">Room {{ item.room }}</div>
                        <div class="text-caption">{{ item.queue || item.service || 'Guest request' }} · {{ item.id.slice(0, 8) }}</div>
                      </div>
                    </v-expansion-panel-title>
                    <v-expansion-panel-text>
                      <v-chip v-if="item.overdue" size="small" color="error" class="mb-3">Overdue</v-chip>
                      <v-list density="compact">
                        <v-list-item title="Intake" subtitle="Request recorded" />
                        <v-list-item title="Reviewer" :subtitle="item.trace?.model || (item.trace ? 'Policy fallback' : 'Waiting for reviewer')" />
                        <v-list-item v-for="entry in item.trace?.offered || []" :key="entry.tool" :title="entry.tool"
                                     :subtitle="'Offered options: ' + entry.choices.join(', ')" />
                        <v-list-item v-if="item.trace?.selected" title="Tool selected" :subtitle="item.trace.selected.tool + ' · ' + item.trace.selected.argument + ' = ' + item.trace.selected.value" />
                        <v-list-item v-if="item.trace?.service_rule || item.trace?.issue" title="Routing evidence" :subtitle="item.trace.service_rule || item.trace.issue" />
                        <v-list-item v-if="item.delivery" title="Work order" :subtitle="item.delivery" />
                        <v-list-item v-if="item.answered" title="Guest update" subtitle="Response saved" />
                      </v-list>
                    </v-expansion-panel-text>
                  </v-expansion-panel>
                </v-expansion-panels>
              </v-sheet>
            </v-col>
          </v-row>
        </template>
        <v-row v-if="deskView === 'workflow'">
          <v-col cols="12" md="7">
            <v-card title="Agent and workflow responsibilities" variant="outlined">
              <v-list lines="two">
                <v-list-item v-for="(role, key) in workflowRoles" :key="key" :title="role.label" :subtitle="role.scope">
                  <template #append><v-chip size="small" variant="tonal">{{ role.kind }}</v-chip></template>
                </v-list-item>
              </v-list>
            </v-card>
          </v-col>
          <v-col cols="12" md="5">
            <v-card title="Repository and releases" variant="outlined">
              <v-list lines="two">
                <v-list-item href="https://github.com/starbvuks/limi-hotel" target="_blank" rel="noopener noreferrer" title="Hotel repository" subtitle="Release definitions, wiki and room templates" prepend-icon="mdi-github" />
                <v-list-item href="https://github.com/starbvuks/limi-hotel/actions" target="_blank" rel="noopener noreferrer" title="GitHub Actions" subtitle="Prepare property files, validate and build releases" prepend-icon="mdi-play-box-outline" />
                <v-list-item href="https://github.com/starbvuks/limi-hotel/blob/main/config/project.json" target="_blank" rel="noopener noreferrer" title="GitHub Projects configuration" subtitle="Board fields and room filters" prepend-icon="mdi-view-column-outline" />
              </v-list>
            </v-card>
          </v-col>
        </v-row>
      </template>
      <template v-if="person.role === 'guest'">
        <v-card title="Request service" variant="outlined">
        <v-card-text>
        <v-form @submit.prevent="submitRequest">
          <v-textarea v-model.trim="message" label="What can we help with?" maxlength="500" counter rows="2" />
          <v-btn type="submit" color="primary" :disabled="busy || !message">Send request</v-btn>
        </v-form>
        </v-card-text>
        </v-card>
        <v-card title="Your requests" variant="outlined">
          <v-card-text v-if="!cases.length">No requests yet.</v-card-text>
          <v-list v-else>
            <v-list-item v-for="item in cases.slice().reverse()" :key="item.id" :title="item.request" :subtitle="caseLabel(item)"
              :prepend-icon="item.status === 'completed' ? 'mdi-check-circle-outline' : 'mdi-clock-outline'" />
          </v-list>
        </v-card>
      </template>
      <template v-if="person.role === 'staff'">
        <v-card variant="outlined" rounded="lg">
          <v-card-title class="d-flex flex-wrap align-center justify-space-between">
            <span>My properties</span>
            <v-btn v-if="availableSites.length" color="primary" variant="tonal" prepend-icon="mdi-plus"
                   @click="linking = !linking">{{ linking ? 'Cancel' : 'Connect property' }}</v-btn>
          </v-card-title>
          <v-list>
            <v-list-item v-for="grant in grants" :key="grant.id" :title="grant.label"
              :subtitle="grant.problem || (grant.coverage ? (grant.coverage.active ? 'On shift' : 'Off shift') + ' · Floors ' + grant.coverage.floors.join(', ') + ' · ' + grant.cards.length + ' open' : 'Checking access…')">
              <template #prepend><v-icon :color="grant.problem ? 'warning' : grant.coverage?.active ? 'success' : 'grey'" icon="mdi-domain" /></template>
              <template #append><v-btn variant="text" :disabled="busy" @click="disconnect(grant)">Disconnect</v-btn></template>
            </v-list-item>
          </v-list>
          <v-card-text v-if="linking && availableSites.length">
            <v-form @submit.prevent="connect">
              <p class="mb-4">First time here? Paste the staff invitation from the other front desk. Returning staff can sign in with the same passkey.</p>
              <v-text-field v-model.trim="linkUrl" label="Staff invitation link" type="password" autocomplete="off" variant="outlined" />
              <template v-if="!linkUrl">
                <v-select v-model="linkSite" :items="availableSites" item-title="label" item-value="id" label="Previously linked property" />
                <v-text-field v-model.trim="linkUser" label="Username at that property" autocomplete="off" />
              </template>
              <v-btn color="primary" type="submit" :loading="busy" :disabled="!linkUrl && (!linkSite || !linkUser)">Verify with my passkey</v-btn>
            </v-form>
          </v-card-text>
        </v-card>
        <div class="d-flex align-center flex-wrap ga-3">
          <h2 class="text-h5 font-weight-bold">Open work · {{ cards.length }}</h2>
          <v-spacer />
          <v-select v-if="grants.length > 1" v-model="siteFilter" clearable label="All properties" style="max-width: 260px"
                    density="compact" hide-details :items="grants" item-title="label" item-value="id" />
        </div>
        <v-alert v-if="!cards.length" variant="tonal" type="info">No visible work for the selected properties. Check shift and connection status above.</v-alert>
        <v-row>
          <v-col v-for="card in cards" :key="card.site + '/' + card.id" cols="12" md="6">
            <v-card variant="outlined" rounded="lg" class="h-100">
              <v-card-text>
                <div class="d-flex align-center flex-wrap ga-2 mb-3">
                  <v-chip color="primary" label>{{ card.label }}</v-chip>
                  <strong>Room {{ card.room }}</strong>
                  <v-spacer />
                  <v-chip :color="card.overdue ? 'error' : 'secondary'" variant="tonal">{{ card.overdue ? 'Overdue' : card.status }}</v-chip>
                </div>
                <p class="text-h6 mb-2">{{ card.request }}</p>
                <p>{{ card.queue }} · Due {{ new Date(card.due * 1000).toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'}) }}</p>
                <p v-if="!card.actions.length" class="mt-2">Waiting for handoff acceptance.</p>
                <v-checkbox v-if="card.completion && card.actions.includes('complete')" v-model="confirmed"
                   :value="card.site + '/' + card.id" :label="card.completion" hide-details />
              </v-card-text>
              <v-card-actions>
                <v-btn v-for="action in card.actions" :key="action" :disabled="busy || (action === 'complete' && !!card.completion && !confirmed.includes(card.site + '/' + card.id))"
                       color="primary" variant="flat" block @click="updateWork(card, action)">{{ action }} · {{ card.label }} · {{ card.room }}</v-btn>
              </v-card-actions>
            </v-card>
          </v-col>
        </v-row>
      </template>
    </template>
  </div>
  </v-container>
</template>
<script>
export default {
    data() {
        const directory = __HOTEL_DIRECTORY__
        const selected = new URLSearchParams(location.search).get("property")
        const current = directory.find(s => s.id === selected) || directory[0] || {id: "", label: "Hotel"}
        return {
            directory, current, grants: [], linking: false, linkUrl: "", linkUser: "", linkSite: "",
            staffKey: "", confirmed: [], siteFilter: null,
            username: "", code: "", token: "", person: null, busy: false, error: "", notice: "",
            desk: null, invite: null, room: null, guestName: "", guestUser: "", staffName: "", staffUser: "",
            profile: null, confirmCheckout: null, confirmStaff: null, message: "", requestKey: null,
            cases: [], timer: null,
            starting: true, needsSetup: false, accessMode: "sign-in", setupName: "", setupInvite: null,
            deskView: "stays", boardRoom: null, board: [], workflowRoles: {},
        }
    },
    computed: {
        availableSites() {
            return this.directory.filter(site => !this.grants.some(grant => grant.id === site.id))
        },
        cards() {
            return this.grants.filter(g => !this.siteFilter || g.id === this.siteFilter)
                .flatMap(g => g.cards.map(card => ({...card, site: g.id, label: g.label})))
                .sort((a, b) => a.due - b.due || a.site.localeCompare(b.site))
        },
        selectedStay() {
            return this.desk?.stays.find(stay => stay.room === this.room)
        },
        inviteLink() {
            if (!this.invite) return ""
            const invite = new URLSearchParams({username: this.invite.username, invitation: this.invite.code})
            return location.origin + location.pathname + (this.current.id ? "?property=" + this.current.id : "") + "#" + invite.toString()
        },
        lanes() {
            const inbox = [
                {name: "Review", color: "warning", items: []},
                {name: "Queued", color: "info", items: []},
                {name: "In progress", color: "primary", items: []},
                {name: "Closed", color: "success", items: []},
            ]
            for (const item of this.board) {
                if (this.boardRoom && item.room !== this.boardRoom) continue
                const closed = [item.delivery, item.status].some(state => ["completed", "cancelled", "closed"].includes(state))
                const lane = closed || item.answered ? 3 :
                    item.delivery === "claimed" ? 2 : item.delivery ? 1 : 0
                inbox[lane].items.push(item)
            }
            return inbox
        },
    },
    watch: {
        message() { this.requestKey = null },
    },
    async mounted() {
        document.addEventListener("visibilitychange", this.onVisibility)
        const invite = new URLSearchParams(location.hash.slice(1))
        if (invite.has("username") && invite.has("invitation")) {
            this.username = invite.get("username")
            this.code = invite.get("invitation")
            this.accessMode = "register"
            history.replaceState(history.state, "", location.pathname + location.search)
        }
        try {
            const result = await this.api("/identity/setup")
            this.needsSetup = result.needs_setup
            if (this.needsSetup && this.accessMode === "sign-in") this.accessMode = "setup"
        } catch (err) {
            if (err.status !== 404) this.error = err.message
        } finally {
            this.starting = false
        }
    },
    unmounted() {
        document.removeEventListener("visibilitychange", this.onVisibility)
        clearInterval(this.timer)
    },
    methods: {
        onVisibility() {
            if (this.person?.role !== "staff") return
            if (document.hidden) {
                for (const grant of this.grants) {
                    grant.revision++
                    grant.cards = []
                    grant.coverage = null
                }
                this.confirmed = []
            } else this.refresh().catch(err => { this.error = err.message })
        },
        startStaff(site, result) {
            this.staffKey = result.staff_key
            this.grants.push({...site, token: result.token, person: result.person, cards: [], coverage: null,
                              expires: result.expires, problem: "", revision: 0})
            this.linkUser = this.person.username
            this.linkUrl = this.linkSite = ""
            this.linking = false
            this.siteFilter = null
        },
        connect() {
            return this.act(async () => {
                let id = this.linkSite
                const input = {username: this.linkUser}
                const purpose = this.linkUrl ? "link" : "login"
                if (this.linkUrl) {
                    const url = new URL(this.linkUrl)
                    const invitation = new URLSearchParams(url.hash.slice(1))
                    if (url.origin !== location.origin || url.pathname !== location.pathname || !invitation.get("invitation")) {
                        throw new Error("Paste a staff invitation from this workspace.")
                    }
                    id = url.searchParams.get("property")
                    input.username = invitation.get("username")
                    input.code = invitation.get("invitation")
                    input.staff_key = this.staffKey
                }
                const site = this.availableSites.find(s => s.id === id)
                if (!site) throw new Error("Choose a different property in this workspace.")
                const path = "/identity/" + purpose
                const start = await this.api(path + "/begin", input, "", id)
                const publicKey = PublicKeyCredential.parseRequestOptionsFromJSON(start.options.publicKey)
                const credential = await navigator.credentials.get({publicKey})
                const result = await this.api(path + "/finish", {
                    ...input, challenge_id: start.challenge_id, credential: credential.toJSON(),
                }, "", id)
                if (result.person.role !== "staff" || result.staff_key !== this.staffKey || !this.person) {
                    await this.api("/identity/logout", {}, result.token, id)
                    throw new Error("Only the same staff passkey can join this queue.")
                }
                this.startStaff(site, result)
                this.notice = site.label + " connected."
                await this.refresh()
            })
        },
        forget(grant) {
            grant.revision++
            grant.cards = []
            this.grants = this.grants.filter(g => g !== grant)
            this.confirmed = this.confirmed.filter(key => !key.startsWith(grant.id + "/"))
            if (this.siteFilter === grant.id) this.siteFilter = null
            if (!this.grants.length) this.clearSession()
            else this.person = this.grants[0].person
        },
        disconnect(grant) {
            return this.act(async () => {
                this.forget(grant)
                await this.api("/identity/logout", {}, grant.token, grant.id)
            })
        },
        async refreshGrant(grant) {
            const revision = ++grant.revision
            try {
                const data = await this.api("/work", undefined, grant.token, grant.id)
                if (revision !== grant.revision) return
                if (grant.id && data.property !== grant.id) throw new Error("Property mismatch")
                grant.coverage = data.coverage
                grant.cards = data.cards
                this.confirmed = this.confirmed.filter(key => !key.startsWith(grant.id + "/") ||
                    data.cards.some(c => key === grant.id + "/" + c.id && c.actions.includes("complete")))
                grant.problem = ""
            } catch (err) {
                if (revision !== grant.revision) return
                grant.cards = []
                grant.coverage = null
                this.confirmed = this.confirmed.filter(key => !key.startsWith(grant.id + "/"))
                if ([401, 403].includes(err.status) || grant.expires * 1000 <= Date.now()) {
                    this.forget(grant)
                    this.notice = grant.label + " access ended. Its work has been removed."
                } else grant.problem = "Unavailable · work hidden until the desk reconnects"
            }
        },
        async api(path, body, token = this.token, site = this.current.id) {
            const headers = {Accept: "application/json"}
            if (site) headers["X-Hotel-Property"] = site
            if (token) headers.Authorization = "Bearer " + token
            if (body !== undefined) headers["Content-Type"] = "application/json"
            const response = await fetch("/identity-api" + path, {
                method: body === undefined ? "GET" : "POST",
                headers,
                body: body === undefined ? undefined : JSON.stringify(body),
                credentials: "omit", redirect: "error",
                cache: "no-store",
                signal: AbortSignal.timeout(8000),
            })
            const data = await response.json().catch(() => {
                if (response.ok) throw new Error("The desk returned an unreadable response.")
                return {}
            })
            if (!response.ok) {
                if (response.status === 401 && token && token === this.token) this.clearSession()
                const messages = {
                    identity_unavailable: "That account is unavailable. Check your username or contact the front desk.",
                    invite_invalid_or_used: "The invitation is invalid, expired or already used. Ask the front desk for a fresh code.",
                    grant_invalid_or_expired: "Your session ended. Sign in again if your access is still active.",
                    guest_already_bound_to_active_stay: "This guest already belongs to an active stay.",
                    select_existing_stay: "This room already has an active stay. Refresh and try again.",
                    active_stay_changed: "The room's stay changed. Refresh and try again.",
                    identity_already_exists: "This username exists with different details. Use a unique username or its original details.",
                    identity_already_registered: "This staff member already has a passkey.",
                    work_unavailable: "This item is no longer available. The queue will refresh.",
                    invalid_username: "Use a username of 3–40 letters, numbers, periods, hyphens or underscores.",
                    setup_in_progress: "An operator is already setting up this desk. Finish in that tab or retry when the invitation expires.",
                    setup_already_started: "Use the original username and display name to finish setup.",
                    desk_already_set_up: "This desk already has its first operator. Sign in with that passkey.",
                }
                const error = new Error(messages[data.error] || data.error?.replaceAll("_", " ") || "The desk is unavailable.")
                error.status = response.status
                throw error
            }
            return data
        },
        async act(fn) {
            if (this.busy) return
            this.busy = true
            this.error = ""
            this.notice = ""
            try {
                await fn()
            } catch (err) {
                this.error = err.name === "NotAllowedError" ? "The browser cancelled or could not complete the passkey request." : err.message
            } finally {
                this.busy = false
            }
        },
        authenticate(register, setup = false) {
            return this.act(async () => {
                if (!window.isSecureContext || !window.PublicKeyCredential?.parseCreationOptionsFromJSON ||
                    !window.PublicKeyCredential?.parseRequestOptionsFromJSON) {
                    throw new Error("Open this page directly in an up-to-date browser at its localhost address to use passkeys.")
                }
                const purpose = register ? "register" : "login"
                const input = {username: this.username}
                if (setup) {
                    if (!this.setupInvite || this.setupInvite.expiresAt <= Date.now()) {
                        const invitation = await this.api("/identity/setup", {
                            username: this.username, display_name: this.setupName,
                        })
                        this.setupInvite = {...invitation, expiresAt: Date.now() + invitation.expires_in * 1000}
                    }
                    input.username = this.setupInvite.username
                    input.code = this.setupInvite.code
                } else if (register) input.code = this.code
                const start = await this.api("/identity/" + purpose + "/begin", input)
                const options = start.options.publicKey
                const credential = register
                    ? await navigator.credentials.create({publicKey: PublicKeyCredential.parseCreationOptionsFromJSON(options)})
                    : await navigator.credentials.get({publicKey: PublicKeyCredential.parseRequestOptionsFromJSON(options)})
                if (!credential) throw new Error("The browser did not return a passkey.")
                const result = await this.api("/identity/" + purpose + "/finish", {
                    ...input, challenge_id: start.challenge_id, credential: credential.toJSON(),
                })
                this.code = ""
                this.setupInvite = null
                this.needsSetup = false
                this.person = result.person
                if (result.person.role === "staff") this.startStaff(this.current, result)
                else this.token = result.token
                this.timer = setInterval(() => {
                    if (this.busy || document.hidden) return
                    this.refresh().catch(err => { this.error = err.message })
                }, 2500)
                await this.refresh()
            })
        },
        async refresh() {
            if (this.person?.role === "staff") return Promise.all(this.grants.map(g => this.refreshGrant(g)))
            const token = this.token
            if (!token) return
            if (this.person.role === "operator") {
                const [result, board] = await Promise.all([
                    this.api("/identity/desk", undefined, token),
                    this.api("/identity/board", undefined, token),
                ])
                if (token === this.token) {
                    this.desk = result
                    this.board = board.items
                    this.workflowRoles = board.roles
                }
            } else if (this.person.role === "guest") {
                const result = await this.api("/status", undefined, token)
                if (token === this.token) this.cases = result.cases
            }
        },
        clearSession() {
            clearInterval(this.timer)
            this.token = ""
            this.person = null
            this.desk = null
            this.invite = null
            this.cases = []
            this.board = []
            this.workflowRoles = {}
            for (const grant of this.grants) grant.revision++
            this.grants = []
            this.confirmed = []
            this.siteFilter = null
            this.staffKey = this.linkUrl = this.linkSite = this.linkUser = ""
            this.linking = false
            this.message = ""
            this.room = this.profile = this.confirmCheckout = this.confirmStaff = null
            this.guestName = this.guestUser = this.staffName = this.staffUser = ""
            this.accessMode = "sign-in"
            this.deskView = "stays"
        },
        copyInvite() {
            return this.act(async () => {
                await navigator.clipboard.writeText(this.inviteLink)
                this.notice = "Invitation link copied."
            })
        },
        signOut() {
            return this.act(async () => {
                try {
                    if (this.grants.length) {
                        const results = await Promise.allSettled(this.grants.map(g => this.api("/identity/logout", {}, g.token, g.id)))
                        if (results.some(r => r.status === "rejected")) this.notice = "Signed out locally. An unreachable desk session may last until expiry."
                    } else await this.api("/identity/logout", {})
                } finally {
                    this.clearSession()
                }
            })
        },
        inviteGuest() {
            return this.act(async () => {
                this.invite = null
                const result = await this.api("/identity/guest/invite", {
                    room: this.room, stay: this.selectedStay?.id,
                    username: this.guestUser, display_name: this.guestName,
                })
                this.invite = result.code ? result : null
                this.notice = result.registered ? "Guest admitted. They can sign in with their existing passkey." : "Guest admitted. Share the one-time invitation shown above."
                this.guestName = this.guestUser = ""
                await this.refresh()
            })
        },
        inviteStaff() {
            return this.act(async () => {
                this.invite = null
                this.invite = await this.api("/identity/staff/invite", {
                    username: this.staffUser, display_name: this.staffName, profile: this.profile,
                })
                this.notice = "Staff invitation created. Share the one-time invitation shown above."
                this.staffName = this.staffUser = ""
                await this.refresh()
            })
        },
        revokeStaff(staff) {
            return this.act(async () => {
                await this.api("/identity/staff/revoke", {username: staff.username})
                this.confirmStaff = null
                this.invite = null
                this.notice = "Staff access revoked. Any active claims returned to the queue."
                await this.refresh()
            })
        },
        checkout(stay) {
            return this.act(async () => {
                await this.api("/stays/checkout", {stay: stay.id})
                this.confirmCheckout = null
                this.invite = null
                this.notice = "Stay closed. Guest access and pending invitations were revoked."
                await this.refresh()
            })
        },
        submitRequest() {
            return this.act(async () => {
                this.requestKey ??= crypto.randomUUID()
                await this.api("/requests", {message: this.message, key: this.requestKey})
                this.message = ""
                await this.refresh()
            })
        },
        updateWork(card, action) {
            return this.act(async () => {
                const grant = this.grants.find(g => g.id === card.site)
                if (!grant || !grant.cards.some(c => c.id === card.id && c.actions.includes(action))) return
                const body = card.site ? {property: card.site} : {}
                const key = card.site + "/" + card.id
                if (action === "complete" && card.completion) {
                    if (!this.confirmed.includes(key)) return
                    body.confirmation = card.completion
                }
                try {
                    await this.api("/work/" + card.id + "/" + action, body, grant.token, grant.id)
                    this.notice = card.label + " · Room " + card.room + (action === "complete" ? " completed." : " assigned to you.")
                } finally {
                    this.confirmed = this.confirmed.filter(value => value !== key)
                    await this.refreshGrant(grant)
                }
            })
        },
        caseLabel(item) {
            if (item.response) return item.response
            if (item.status === "completed") return "Completed"
            if (item.delivery === "claimed") return "Assigned to staff"
            if (item.review === "referred") return "Awaiting front desk review"
            if (item.delivery) return "Sent to " + (item.review_queue || "staff")
            return "Received · Awaiting review"
        },
    },
}
</script>
