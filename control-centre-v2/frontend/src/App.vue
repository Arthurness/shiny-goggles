<script setup lang="ts">
import { onMounted } from 'vue'
import { useWsStore } from '@/stores/websocket'
import { useAgentStore } from '@/stores/agents'
import { useTaskStore } from '@/stores/tasks'
import { useSystemStore } from '@/stores/system'
import { RouterView } from 'vue-router'

const wsStore = useWsStore()
const agentStore = useAgentStore()
const taskStore = useTaskStore()
const systemStore = useSystemStore()

onMounted(async () => {
  // Initialize stores
  await Promise.all([
    wsStore.connect(),
    agentStore.fetchAgents(),
    taskStore.fetchTasks(50),
    systemStore.fetchStatus(),
  ])
})
</script>

<template>
  <RouterView />
</template>