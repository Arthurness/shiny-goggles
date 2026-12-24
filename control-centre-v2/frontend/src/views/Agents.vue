<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAgentStore } from '@/stores/agents'

const router = useRouter()
const agentStore = useAgentStore()
const loading = ref(false)
const actionLoading = ref<string | null>(null)

onMounted(async () => {
  await agentStore.fetchAgents()
})

async function handleAction(agentId: string, action: 'start' | 'stop' | 'restart') {
  actionLoading.value = agentId
  try {
    await agentStore.controlBridge(agentId, action)
  } finally {
    actionLoading.value = null
  }
}

function getStatusColor(status: string) {
  switch (status) {
    case 'healthy': return 'badge-healthy'
    case 'unhealthy': return 'badge-unhealthy'
    case 'stopped': return 'badge-warning'
    default: return 'badge-info'
  }
}
</script>

<template>
  <div class="space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold">Agents</h1>
      <button 
        @click="agentStore.fetchAgents"
        :disabled="loading"
        class="btn btn-secondary"
      >
        <svg v-if="loading" class="w-4 h-4 animate-spin mr-2" fill="none" viewBox="0 0 24 24">
          <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
          <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
        </svg>
        Refresh
      </button>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      <div 
        v-for="agent in agentStore.agentList" 
        :key="agent.id"
        class="card card-hover"
      >
        <div class="flex items-start justify-between mb-4">
          <div>
            <h3 class="text-lg font-semibold text-dark-text">{{ agent.name || agent.id }}</h3>
            <p class="text-sm text-dark-muted font-mono">{{ agent.id }}</p>
          </div>
          <span :class="getStatusColor(agent.status)">{{ agent.status }}</span>
        </div>

        <div class="space-y-2 mb-4 text-sm">
          <div class="flex items-center gap-2 text-dark-muted">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" /></svg>
            <span>Port {{ agent.port }}</span>
          </div>
          <div class="flex items-center gap-2 text-dark-muted" v-if="agent.latency_ms">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
            <span>{{ agent.latency_ms.toFixed(0) }}ms latency</span>
          </div>
          <div class="flex items-center gap-2 text-dark-muted" v-if="agent.error">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" /></svg>
            <span class="truncate max-w-xs">{{ agent.error }}</span>
          </div>
        </div>

        <div class="flex flex-wrap gap-1 mb-4">
          <span 
            v-for="cap in agent.capabilities" 
            :key="cap"
            class="badge badge-info"
          >{{ cap }}</span>
        </div>

        <div class="flex gap-2 pt-3 border-t border-dark-border">
          <button
            v-for="action in ['start', 'stop', 'restart']"
            :key="action"
            @click="handleAction(agent.id, action)"
            :disabled="actionLoading === agent.id || (action === 'start' && agent.bridge_running) || (action === 'stop' && !agent.bridge_running)"
            class="btn btn-secondary flex-1 text-xs"
            :class="action === 'stop' ? 'btn-danger' : action === 'restart' ? 'btn-primary' : ''"
          >
            <svg v-if="actionLoading === agent.id" class="w-4 h-4 animate-spin mr-1" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg>
            {{ action.charAt(0).toUpperCase() + action.slice(1) }}
          </button>
        </div>

        <router-link 
          :to="`/agents/${agent.id}`"
          class="block text-center text-sm text-primary-400 hover:underline mt-2"
        >
          View Details →
        </router-link>
      </div>
    </div>

    <div v-if="agentStore.agentList.length === 0" class="card text-center py-12">
      <svg class="w-16 h-16 mx-auto mb-4 text-dark-muted" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2" />
      </svg>
      <p class="text-dark-muted">No agents configured</p>
    </div>
  </div>
</template>