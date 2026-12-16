<script setup>
import {
  Building2,
  ArrowRight,
  KeyRound,
  ArrowUpRight,
  Fingerprint,
  LoaderCircle,
  BellRing,
} from '@lucide/vue'
import { Input } from '@/ui/input'
import { Label } from '@/ui/label'
import { Button } from '@/ui/button'
import { Skeleton } from '@/ui/skeleton'
import { ref } from 'vue'
const props = defineProps({ desk: Object })
const failed = ref(false)
const d = props.desk
function changeMode(mode) {
  d.error = ''
  d.accessMode = mode
}
</script>
<template>
  <main class="grid min-h-svh lg:grid-cols-2">
    <section class="flex flex-col gap-10 p-6 md:p-10 lg:pr-6">
      <header class="flex items-center justify-between">
        <div class="flex items-center gap-2.5 font-semibold text-base tracking-tight">
          <span class="grid size-8 place-items-center bg-primary text-white rounded-lg"
            ><BellRing class="size-4" /></span
          >LIMI Hotels
        </div>
        <Button v-if="!d.code" as-child variant="outline" size="sm"
          ><a href="?rehearsal">One-screen demo <ArrowRight /></a
        ></Button>
      </header>
      <div class="flex flex-1 items-center justify-center">
        <div class="grid w-full max-w-sm gap-7">
          <nav
            class="flex flex-wrap gap-1 rounded-lg bg-muted p-1 w-fit"
            aria-label="Choose property"
            v-if="d.accessMode !== 'register'"
          >
            <a
              v-for="site in d.directory"
              :key="site.id"
              :href="'?property=' + site.id"
              :aria-current="site.id === d.current.id ? 'page' : undefined"
              class="rounded-md px-3 py-1.5 text-sm font-medium text-muted-foreground hover:text-foreground aria-[current=page]:bg-white aria-[current=page]:text-foreground aria-[current=page]:shadow-sm"
              >{{ site.label }}</a
            >
          </nav>
          <div v-else class="flex gap-2 items-center font-medium">
            <Building2 class="size-4" />{{ d.current.label }}
          </div>
          <Skeleton v-if="d.starting" class="h-60 w-full" />
          <template v-else>
            <div class="space-y-2">
              <h1>
                {{
                  d.accessMode === 'setup'
                    ? 'Set up your front desk'
                    : d.accessMode === 'register'
                      ? 'Accept your invitation'
                      : 'Welcome back'
                }}
              </h1>
              <p>
                {{
                  d.accessMode === 'setup'
                    ? 'Create the first desk account to check in guests, invite staff and track requests.'
                    : d.accessMode === 'register'
                      ? 'Save a passkey for this invitation. Your workspace will open automatically.'
                      : 'Enter your username and use your passkey to open your workspace.'
                }}
              </p>
            </div>
            <form
              class="grid gap-5"
              @submit.prevent="d.authenticate(d.accessMode !== 'sign-in', d.accessMode === 'setup')"
            >
              <div v-if="d.accessMode === 'setup'" class="grid gap-2">
                <div class="flex items-center justify-between">
                  <Label for="display">Display name</Label>
                  <button
                    v-if="d.current.example && !d.setupInvite"
                    type="button"
                    class="text-sm font-medium text-blue-700 hover:underline"
                    @click="d.fillExample('setup')"
                  >
                    Fill example
                  </button>
                </div>
                <Input
                  id="display"
                  class="h-11"
                  v-model="d.setupName"
                  required
                  maxlength="80"
                  :disabled="!!d.setupInvite"
                  placeholder="Alex Morgan"
                />
              </div>
              <div class="grid gap-2">
                <Label for="username">Username</Label>
                <Input
                  id="username"
                  class="h-11"
                  v-model="d.username"
                  required
                  minlength="3"
                  maxlength="40"
                  autocomplete="username"
                  autocapitalize="none"
                  :disabled="!!d.setupInvite"
                  placeholder="alex.morgan"
                />
              </div>
              <div v-if="d.accessMode === 'register' && !d.linkOpened" class="grid gap-2">
                <Label for="code">Invitation code</Label
                ><Input v-model="d.code" id="code" type="password" required />
              </div>
              <p v-if="d.error" role="alert" class="text-red-700">{{ d.error }}</p>
              <Button class="w-full h-11" :disabled="d.busy">
                <LoaderCircle v-if="d.busy" class="animate-spin" /><Fingerprint v-else />
                {{
                  d.setupInvite
                    ? 'Resume passkey setup'
                    : d.accessMode === 'setup'
                      ? 'Create front desk'
                      : d.accessMode === 'register'
                        ? 'Create passkey'
                        : 'Sign in with passkey'
                }}
                <ArrowRight class="ml-auto" />
              </Button>
              <p class="text-center text-xs flex gap-1.5 items-center justify-center">
                <KeyRound class="size-3.5" />Use your device’s screen lock when prompted.
              </p>
            </form>
            <div v-if="!d.needsSetup" class="border-t pt-5 text-center">
              <button
                class="font-medium hover:underline"
                @click="changeMode(d.accessMode === 'register' ? 'sign-in' : 'register')"
              >
                {{ d.accessMode === 'register' ? 'Sign in instead' : 'I have an invitation code' }}
              </button>
            </div>
          </template>
        </div>
      </div>
      <footer class="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
        <span>Local rehearsal · Test accounts only</span>
        <a
          v-for="other in d.directory.filter((x) => x.id !== d.current.id)"
          :key="other.id"
          class="flex gap-1 items-center font-medium hover:underline"
          :href="'?property=' + other.id"
          target="_blank"
          rel="noopener noreferrer"
          >Open {{ other.label }} <ArrowUpRight class="size-3.5"
        /></a>
      </footer>
    </section>
    <aside
      class="relative hidden lg:block m-4 overflow-hidden rounded-2xl bg-linear-to-br from-slate-600 to-zinc-950"
    >
      <img
        v-if="d.current.photo && !failed"
        class="absolute inset-0 h-full w-full object-cover"
        :src="'/desk-assets/' + d.current.photo + '.jpg'"
        alt=""
        @error="failed = true"
      />
      <div
        class="absolute inset-x-0 bottom-0 bg-linear-to-t from-black/85 via-black/40 to-transparent px-10 pt-36 pb-10 text-white"
      >
        <div class="flex items-center gap-2 text-xs font-medium tracking-[.18em] uppercase">
          <Building2 class="size-4" /> Property {{ String(d.siteNumber).padStart(2, '0') }}
        </div>
        <div class="mt-3 text-5xl tracking-tight font-medium">{{ d.current.label }}</div>
      </div>
    </aside>
  </main>
</template>
