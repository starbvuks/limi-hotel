<template>
  <div class="d-flex flex-column ga-4">
    <v-alert v-if="error" type="error" variant="tonal" role="alert">{{ error }}</v-alert>
    <v-alert v-if="notice" type="info" variant="tonal" role="status">{{ notice }}</v-alert>
    <template v-if="!person">
      <p>Use the username and one-time code from the front desk to register a passkey. Returning guests and staff can sign in with their saved passkey.</p>
      <v-form @submit.prevent="authenticate(false)">
        <v-text-field v-model.trim="username" label="Username" autocomplete="username" maxlength="40" />
        <v-text-field v-model.trim="code" label="One-time registration code" type="password" autocomplete="off" />
        <div class="d-flex flex-wrap ga-2">
          <v-btn type="submit" color="primary" :disabled="busy || !username">Sign in with passkey</v-btn>
          <v-btn variant="outlined" :disabled="busy || !username || !code" @click="authenticate(true)">Register passkey</v-btn>
        </div>
      </v-form>
    </template>
    <template v-else>
      <div class="d-flex flex-wrap ga-3 align-center">
        <strong>{{ person.display_name }}</strong>
        <span>{{ person.role === 'guest' ? 'Room ' + person.room : person.role === 'operator' ? 'Front desk' : 'Staff' }}</span>
        <v-btn variant="text" @click="signOut">Sign out</v-btn>
      </div>
      <template v-if="person.role === 'operator' && desk">
        <v-card v-if="invite" title="One-time invitation" variant="outlined">
          <v-card-text>
            <p class="mb-3">Give this code directly to {{ invite.username }}. It expires in 10 minutes.</p>
            <v-text-field :model-value="invite.code" label="Registration code" readonly />
            <v-btn variant="text" @click="invite = null">Dismiss invitation</v-btn>
          </v-card-text>
        </v-card>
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
        <v-card title="Staff access" variant="outlined">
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
      </template>
      <template v-if="person.role === 'guest'">
        <v-form @submit.prevent="submitRequest">
          <v-textarea v-model.trim="message" label="What can we help with?" maxlength="500" counter rows="2" />
          <v-btn type="submit" color="primary" :disabled="busy || !message">Send request</v-btn>
        </v-form>
        <v-card title="Your requests" variant="outlined">
          <v-card-text v-if="!cases.length">No requests yet.</v-card-text>
          <v-list v-else>
            <v-list-item v-for="item in cases" :key="item.id" :title="item.request" :subtitle="caseLabel(item)" />
          </v-list>
        </v-card>
      </template>
      <v-card v-if="person.role === 'staff'" title="Your work queue" variant="outlined">
        <v-card-text v-if="coverage && !coverage.active">Your shift is inactive. New work is unavailable.</v-card-text>
        <v-card-text v-else-if="!cards.length">No assignments in your queue.</v-card-text>
        <v-list v-else>
          <v-list-item v-for="card in cards" :key="card.id" :title="card.request"
                       :subtitle="'Room ' + card.room + ' · ' + card.queue + ' · ' + card.status">
            <template #append>
              <v-btn v-for="action in card.actions" :key="action" :disabled="busy" color="primary" variant="text"
                     @click="updateWork(card, action)">{{ action }}</v-btn>
            </template>
          </v-list-item>
        </v-list>
      </v-card>
    </template>
  </div>
</template>
<script>
export default {
    data() {
        return {
            username: "", code: "", token: "", person: null, busy: false, error: "", notice: "",
            desk: null, invite: null, room: null, guestName: "", guestUser: "", staffName: "", staffUser: "",
            profile: null, confirmCheckout: null, confirmStaff: null, message: "", requestKey: null,
            cases: [], cards: [], coverage: null, timer: null,
        }
    },
    computed: {
        selectedStay() {
            return this.desk?.stays.find(stay => stay.room === this.room)
        },
    },
    watch: {
        message() { this.requestKey = null },
    },
    unmounted() {
        clearInterval(this.timer)
    },
    methods: {
        async api(path, body, token = this.token) {
            const headers = {Accept: "application/json"}
            if (token) headers.Authorization = "Bearer " + token
            if (body !== undefined) headers["Content-Type"] = "application/json"
            const response = await fetch("/identity-api" + path, {
                method: body === undefined ? "GET" : "POST",
                headers,
                body: body === undefined ? undefined : JSON.stringify(body),
                credentials: "omit",
                cache: "no-store",
                signal: AbortSignal.timeout(8000),
            })
            const data = await response.json()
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
                }
                throw new Error(messages[data.error] || data.error?.replaceAll("_", " ") || "The desk is unavailable.")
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
        authenticate(register) {
            return this.act(async () => {
                if (!window.isSecureContext || !window.PublicKeyCredential?.parseCreationOptionsFromJSON ||
                    !window.PublicKeyCredential?.parseRequestOptionsFromJSON) {
                    throw new Error("Open this page directly in an up-to-date browser at its localhost address to use passkeys.")
                }
                const purpose = register ? "register" : "login"
                const input = {username: this.username}
                if (register) input.code = this.code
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
                this.token = result.token
                this.person = result.person
                this.timer = setInterval(() => {
                    if (this.busy || document.hidden) return
                    this.refresh().catch(err => { this.error = err.message })
                }, 2500)
                await this.refresh()
            })
        },
        async refresh() {
            const token = this.token
            if (!token) return
            if (this.person.role === "operator") {
                const result = await this.api("/identity/desk", undefined, token)
                if (token === this.token) this.desk = result
            } else if (this.person.role === "guest") {
                const result = await this.api("/status", undefined, token)
                if (token === this.token) this.cases = result.cases
            } else {
                const result = await this.api("/work", undefined, token)
                if (token === this.token) {
                    this.cards = result.cards
                    this.coverage = result.coverage
                }
            }
        },
        clearSession() {
            clearInterval(this.timer)
            this.token = ""
            this.person = null
            this.desk = null
            this.invite = null
            this.cases = []
            this.cards = []
            this.coverage = null
            this.message = ""
            this.room = this.profile = this.confirmCheckout = this.confirmStaff = null
            this.guestName = this.guestUser = this.staffName = this.staffUser = ""
        },
        signOut() {
            return this.act(async () => {
                try {
                    await this.api("/identity/logout", {})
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
                await this.api("/work/" + card.id + "/" + action, {})
                this.notice = action === "complete" ? "Work completed. The guest can see the update." : "Work assigned to you."
                await this.refresh()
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
