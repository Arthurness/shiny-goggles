<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useAgentStore } from '@/stores/agents'
import { useTaskStore } from '@/stores/tasks'
import { useSystemStore } from '@/stores/system'
import { useWsStore } from '@/stores/websocket'

const agentStore = useAgentStore()
const taskStore = useTaskStore()
const systemStore = useSystemStore()
const wsStore = useWsStore()

const recentTasks = computed(() => taskStore.recentTasks.slice(0, 5))

onMounted(async () => {
  await Promise.all([
    agentStore.fetchAgents(),
    taskStore.fetchTasks(10),
    systemStore.fetchStatus(),
  ])
})

function getStatusColor(status: string) {
  switch (status) {
    case 'healthy': return 'badge-healthy'
    case 'unhealthy': return 'badge-unhealthy'
    case 'stopped': return 'badge-warning'
    default: return 'badge-info'
  }
}

function getTaskStatusColor(status: string) {
  switch (status) {
    case 'completed': return 'badge-healthy'
    case 'running': return 'badge-info'
    case 'failed': return 'badge-unhealthy'
    default: return 'badge-warning'
  }
}

function formatTime(dateString: string) {
  return new Date(dateString).toLocaleTimeString()
}

function formatDuration(start: string, end?: string) {
  const s = new Date(start).getTime()
  const e = end ? new Date(end).getTime() : Date.now()
  const ms = e - s
  if (ms < 1000) return `${ms}ms`
  if (ms < 60000) return `${(ms / 1000).toFixed(1)}s`
  return `${(ms / 60000).toFixed(1)}m`
}
</script>

<template>
  <div class="space-y-6">
    <!-- Header stats -->
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      <div class="card card-hover">
        <div class="flex items-center justify-between">
          <div>
            <p class="text-sm text-dark-muted">Total Agents</p>
            <p class="text-3xl font-bold text-dark-text">{{ agentStore.agentList.length }}</p>
          </div>
          <div class="w-12 h-12 rounded-xl bg-primary-500/20 flex items-center justify-center">
            <svg class="w-6 h-6 text-primary-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
            </svg>
          </div>
        </div>
      </div>

      <div class="card card-hover">
        <div class="flex items-center justify-between">
          <div>
            <p class="text-sm text-dark-muted">Healthy</p>
            <p class="text-3xl font-bold text-green-400">{{ agentStore.healthyAgents.length }}</p>
          </div>
          <div class="w-12 h-12 rounded-xl bg-green-500/20 flex items-center justify-center">
            <svg class="w-6 h-6 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          </div>
        </div>
      </div>

      <div class="card card-hover">
        <div class="flex items-center justify-between">
          <div>
            <p class="text-sm text-dark-muted">Tasks (24h)</p>
            <p class="text-3xl font-bold text-dark-text">{{ taskStore.tasks.length }}</p>
          </div>
          <div class="w-12 h-12 rounded-xl bg-blue-500/20 flex items-center justify-center">
            <svg class="w-6 h-6 text-blue-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
            </svg>
          </div>
        </div>
      </div>

      <div class="card card-hover">
        <div class="flex items-center justify-between">
          <div>
            <p class="text-sm text-dark-muted">System Load</p>
            <p class="text-3xl font-bold" :class="systemStore.status ? (systemStore.status.cpu_percent > 80 ? 'text-red-400' : systemStore.status.cpu_percent > 50 ? 'text-yellow-400' : 'text-green-400') : 'text-dark-muted'">
              {{ systemStore.status?.cpu_percent?.toFixed(1) || '—' }}%
            </p>
          </div>
          <div class="w-12 h-12 rounded-xl bg-purple-500/20 flex items-center justify-center">
            <svg class="w-6 h-6 text-purple-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
          </div>
        </div>
      </div>
    </div>

    <!-- Agent grid + Recent tasks -->
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <!-- Agent Status Grid -->
      <div class="lg:col-span-2 card">
        <div class="flex items-center justify-between mb-4">
          <h3 class="text-lg font-semibold">Agent Status</h3>
          <span class="badge badge-info">{{ agentStore.agentList.length }} agents</span>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div 
            v-for="agent in agentStore.agentList" 
            :key="agent.id"
            class="card-hover p-4 cursor-pointer"
            @click="$router.push(`/agents/${agent.id}`)"
          >
            <div class="flex items-start justify-between">
              <div class="flex-1 min-w-0">
                <div class="flex items-center gap-2 mb-1">
                  <h4 class="font-medium text-dark-text truncate">{{ agent.name || agent.id }}</h4>
                  <span :class="getStatusColor(agent.status)">{{ agent.status }}</span>
                </div>
                <div class="flex items-center gap-3 text-sm text-dark-muted">
                  <span class="flex items-center gap-1">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" /></svg>
                    Port {{ agent.port }}
                  </span>
                  <span v-if="agent.latency_ms" class="flex items-center gap-1">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
                    {{ agent.latency_ms.toFixed(0) }}ms
                  </span>
                </div>
                <div class="flex flex-wrap gap-1 mt-2">
                  <span 
                    v-for="cap in agent.capabilities.slice(0, 3)" 
                    :key="cap"
                    class="badge badge-info"
                  >{{ cap }}</span>
                  <span v-if="agent.capabilities.length > 3" class="badge badge-info">+{{ agent.capabilities.length - 3 }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Recent Tasks -->
      <div class="card">
        <div class="flex items-center justify-between mb-4">
          <h3 class="text-lg font-semibold">Recent Tasks</h3>
          <router-link to="/tasks" class="text-sm text-primary-400 hover:underline">View all</router-link>
        </div>
        <div class="space-y-3 max-h-96 overflow-y-auto scrollbar-thin">
          <div 
            v-for="task in recentTasks" 
            :key="task.id"
            class="card-hover p-3 cursor-pointer"
            @click="$router.push(`/tasks/${task.id}`)"
          >
            <div class="flex items-start justify-between gap-2">
              <div class="flex-1 min-w-0">
                <div class="flex items-center gap-2 mb-1">
                  <span class="font-mono text-sm text-dark-muted">#{{ task.id }}</span>
                  <span :class="getTaskStatusColor(task.status)">{{ task.status }}</span>
                  <span class="text-xs text-dark-muted">{{ formatTime(task.created_at) }}</span>
                </div>
                <p class="text-sm text-dark-text line-clamp-2">{{ task.prompt }}</p>
                <div class="flex items-center gap-3 mt-1 text-xs text-dark-muted">
                  <span>{{ task.agent }}</span>
                  <span>{{ formatDuration(task.created_at, task.completed_at) }}</span>
                </div>
              </div>
            </div>
          </div>
          <div v-if="recentTasks.length === 0" class="text-center py-8 text-dark-muted">
            <svg class="w-12 h-12 mx-auto mb-2 opacity-50" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
            </svg>
            <p>No recent tasks</p>
          </div>
        </div>
      </div>
    </div>

    <!-- System Health -->
    <div class="card" v-if="systemStore.status">
      <h3 class="text-lg font-semibold mb-4">System Resources</h3>
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div>
          <div class="flex items-center justify-between mb-1">
            <span class="text-sm text-dark-muted">CPU</span>
            <span class="text-sm font-medium">{{ systemStore.status.cpu_percent.toFixed(1) }}%</span>
          </div>
          <div class="h-2 bg-dark-bg rounded-full overflow-hidden">
            <div 
              class="h-full rounded-full transition-all duration-300"
              :class="systemStore.status.cpu_percent > 80 ? 'bg-red-500' : systemStore.status.cpu_percent > 50 ? 'bg-yellow-500' : 'bg-green-500'"
              :style="{ width: systemStore.status.cpu_percent + '%' }"
            ></div>
          </div>
        </div>
        <div>
          <div class="flex items-center justify-between mb-1">
            <span class="text-sm text-dark-muted">Memory</span>
            <span class="text-sm font-medium">{{ systemStore.status.memory.percent.toFixed(1) }}%</span>
          </div>
          <div class="h-2 bg-dark-bg rounded-full overflow-hidden">
            <div 
              class="h-full rounded-full transition-all duration-300"
              :class="systemStore.status.memory.percent > 85 ? 'bg-red-500' : systemStore.status.memory.percent > 60 ? 'bg-yellow-500' : 'bg-blue-500'"
              :style="{ width: systemStore.status.memory.percent + '%' }"
            ></div>
          </div>
        </div>
        <div>
          <div class="flex items-center justify-between mb-1">
            <span class="text-sm text-dark-muted">Disk</span>
            <span class="text-sm font-medium">{{ systemStore.status.disk.percent.toFixed(1) }}%</span>
          </div>
          <div class="h-2 bg-dark-bg rounded-full overflow-hidden">
            <div 
              class="h-full rounded-full transition-all duration-300"
              :class="systemStore.status.disk.percent > 90 ? 'bg-red-500' : systemStore.status.disk.percent > 70 ? 'bg-yellow-500' : 'bg-purple-500'"
              :style="{ width: systemStore.status.disk.percent + '%' }"
            ></div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>