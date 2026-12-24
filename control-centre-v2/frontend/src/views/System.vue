<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useSystemStore } from '@/stores/system'
import { useAgentStore } from '@/stores/agents'

const systemStore = useSystemStore()
const agentStore = useAgentStore()

const refreshInterval = ref(30000)
const autoRefresh = ref(true)

onMounted(async () => {
  await systemStore.fetchStatus()
  await agentStore.fetchAgents()
  
  if (autoRefresh.value) {
    setInterval(() => {
      systemStore.fetchStatus()
    }, refreshInterval.value)
  }
})

function formatBytes(bytes: number) {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

function getColor(percent: number) {
  if (percent > 85) return 'bg-red-500'
  if (percent > 60) return 'bg-yellow-500'
  return 'bg-green-500'
}
</script>

<template>
  <div class="space-y-6">
    <h1 class="text-2xl font-bold">System Status</h1>

    <div v-if="systemStore.status" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
      <!-- CPU -->
      <div class="card">
        <div class="flex items-center justify-between mb-4">
          <h3 class="font-semibold">CPU Usage</h3>
          <span class="text-2xl font-bold" :class="systemStore.status.cpu_percent > 80 ? 'text-red-400' : systemStore.status.cpu_percent > 50 ? 'text-yellow-400' : 'text-green-400'">
            {{ systemStore.status.cpu_percent.toFixed(1) }}%
          </span>
        </div>
        <div class="h-3 bg-dark-bg rounded-full overflow-hidden">
          <div 
            class="h-full rounded-full transition-all duration-500"
            :class="getColor(systemStore.status.cpu_percent)"
            :style="{ width: systemStore.status.cpu_percent + '%' }"
          ></div>
        </div>
        <p class="text-sm text-dark-muted mt-2">System CPU utilization</p>
      </div>

      <!-- Memory -->
      <div class="card">
        <div class="flex items-center justify-between mb-4">
          <h3 class="font-semibold">Memory</h3>
          <span class="text-2xl font-bold" :class="systemStore.status.memory.percent > 85 ? 'text-red-400' : systemStore.status.memory.percent > 60 ? 'text-yellow-400' : 'text-green-400'">
            {{ systemStore.status.memory.percent.toFixed(1) }}%
          </span>
        </div>
        <div class="h-3 bg-dark-bg rounded-full overflow-hidden">
          <div 
            class="h-full rounded-full transition-all duration-500"
            :class="getColor(systemStore.status.memory.percent)"
            :style="{ width: systemStore.status.memory.percent + '%' }"
          ></div>
        </div>
        <div class="flex justify-between text-sm text-dark-muted mt-2">
          <span>{{ formatBytes(systemStore.status.memory.available) }} available</span>
          <span>{{ formatBytes(systemStore.status.memory.total) }} total</span>
        </div>
      </div>

      <!-- Disk -->
      <div class="card">
        <div class="flex items-center justify-between mb-4">
          <h3 class="font-semibold">Disk</h3>
          <span class="text-2xl font-bold" :class="systemStore.status.disk.percent > 90 ? 'text-red-400' : systemStore.status.disk.percent > 70 ? 'text-yellow-400' : 'text-purple-400'">
            {{ systemStore.status.disk.percent.toFixed(1) }}%
          </span>
        </div>
        <div class="h-3 bg-dark-bg rounded-full overflow-hidden">
          <div 
            class="h-full rounded-full transition-all duration-500"
            :class="getColor(systemStore.status.disk.percent)"
            :style="{ width: systemStore.status.disk.percent + '%' }"
          ></div>
        </div>
        <div class="flex justify-between text-sm text-dark-muted mt-2">
          <span>{{ formatBytes(systemStore.status.disk.free) }} free</span>
          <span>{{ formatBytes(systemStore.status.disk.total) }} total</span>
        </div>
      </div>

      <!-- Uptime -->
      <div class="card">
        <h3 class="font-semibold mb-4">Uptime</h3>
        <div class="text-3xl font-bold text-dark-text">
          {{ Math.floor(systemStore.status.uptime / 3600) }}h {{ Math.floor((systemStore.status.uptime % 3600) / 60) }}m
        </div>
        <p class="text-sm text-dark-muted mt-2">System uptime</p>
      </div>
    </div>

    <!-- Bridge Status -->
    <div class="card">
      <h2 class="text-lg font-semibold mb-4">Bridge Processes</h2>
      <div class="overflow-x-auto">
        <table class="w-full">
          <thead>
            <tr class="text-left text-sm text-dark-muted border-b border-dark-border">
              <th class="pb-3 px-4">Agent</th>
              <th class="pb-3 px-4">Port</th>
              <th class="pb-3 px-4">Status</th>
              <th class="pb-3 px-4">PID</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-dark-border">
            <tr v-for="agent in agentStore.agentList" :key="agent.id">
              <td class="py-3 px-4">{{ agent.name || agent.id }}</td>
              <td class="py-3 px-4 font-mono">{{ agent.port }}</td>
              <td class="py-3 px-4">
                <span :class="agent.bridge_running ? 'badge-healthy' : 'badge-unhealthy'">
                  {{ agent.bridge_running ? 'Running' : 'Stopped' }}
                </span>
              </td>
              <td class="py-3 px-4 text-dark-muted">—</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- WebSocket Status -->
    <div class="card">
      <h2 class="text-lg font-semibold mb-4">WebSocket Connection</h2>
      <div class="flex items-center gap-4">
        <div :class="['w-3 h-3 rounded-full', systemStore.loading ? 'bg-yellow-400 animate-pulse' : 'bg-green-400']"></div>
        <div>
          <p class="font-medium">Real-time updates: Active</p>
          <p class="text-sm text-dark-muted">Auto-refresh every 30s</p>
        </div>
      </div>
    </div>
  </div>
</template>