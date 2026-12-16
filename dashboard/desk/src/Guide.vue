<script setup>
import { CircleHelp, ArrowUpRight } from '@lucide/vue'
import { Button } from '@/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/ui/dialog'
defineProps({ sites: Array })
</script>
<template>
  <Dialog>
    <DialogTrigger as-child
      ><Button variant="ghost" size="sm"><CircleHelp /> Walkthrough</Button></DialogTrigger
    >
    <DialogContent class="max-h-[90svh] overflow-auto sm:max-w-lg">
      <DialogHeader>
        <DialogTitle>Try a shared shift</DialogTitle>
        <DialogDescription
          >For one device, open the one-screen demo. The steps below are for separate devices or
          windows.</DialogDescription
        >
      </DialogHeader>
      <Button as-child
        ><a href="?rehearsal" target="_blank" rel="noopener noreferrer"
          >Open one-screen demo <ArrowUpRight /></a
      ></Button>
      <div class="flex flex-wrap gap-2">
        <Button v-for="site in sites" :key="site.id" as-child size="sm" variant="outline">
          <a :href="'?property=' + site.id" target="_blank" rel="noopener noreferrer"
            >{{ site.label }} <ArrowUpRight
          /></a>
        </Button>
      </div>
      <ol class="list-decimal pl-5 space-y-4 marker:font-semibold">
        <li>
          <strong>Open each front desk.</strong>
          <p>
            Choose Fill example if available. Create a separate desk passkey for each hotel, or sign in if
            already registered.
          </p>
        </li>
        <li>
          <strong>Invite the same staff member at each hotel.</strong>
          <p>In Staff, pick a shared shift profile. Open the first invitation and create a staff passkey.</p>
        </li>
        <li v-if="sites.length > 1">
          <strong>Connect the other hotels.</strong>
          <p>
            Copy each remaining invitation. In the first staff tab choose Connect hotel, paste the link and
            approve the same staff passkey. Keep that tab open.
          </p>
        </li>
        <li>
          <strong>Check in a guest at each desk.</strong>
          <p>
            In Stays, admit a guest. Open their invitation in a new tab and create their passkey. Send a
            request for a service the staff member covers.
          </p>
        </li>
        <li>
          <strong>Follow the request.</strong>
          <p>
            Open Task board at the desk and select a card for the routing details. In the staff tab, claim a
            job and confirm delivery before completing it. Check the guest tab for the result.
          </p>
        </li>
        <li v-if="sites.length > 1">
          <strong>Check the boundary.</strong>
          <p>Revoke staff access at one desk. Only that hotel should disappear from the shared queue.</p>
        </li>
      </ol>
    </DialogContent>
  </Dialog>
</template>
