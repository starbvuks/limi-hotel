<script setup>
import { Users, BedDouble, Columns3, Workflow } from '@lucide/vue'
import { Badge } from '@/ui/badge'
import { SidebarMenu, SidebarMenuItem, SidebarMenuButton, useSidebar } from '@/ui/sidebar'
defineProps({ view: String, requests: Number })
const emit = defineEmits(['choose'])
const { setOpenMobile } = useSidebar()
const navigation = [
  ['staff', 'Staff', Users],
  ['stays', 'Stays', BedDouble],
  ['board', 'Task board', Columns3],
  ['workflow', 'Agents & workflows', Workflow],
]
function select(key) {
  emit('choose', key)
  setOpenMobile(false)
}
</script>
<template>
  <SidebarMenu>
    <SidebarMenuItem v-for="[key, label, icon] in navigation" :key="key">
      <SidebarMenuButton :is-active="view === key" @click="select(key)" class="h-10">
        <component :is="icon" />{{ label
        }}<Badge v-if="key === 'board' && requests" class="ml-auto">{{ requests }}</Badge>
      </SidebarMenuButton>
    </SidebarMenuItem>
  </SidebarMenu>
</template>
