<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAgentStore } from '@/stores/agents'
import { useTaskStore } from '@/stores/tasks'
import { useMetricsStore } from '@/stores/metrics'
import { Chart, registerables } from 'chart.js'
import { Line } from 'vue-chartjs'

Chart.register(...registerables)

const route = useRoute()
const router = useRouter()
const agentStore = useAgentStore()
const taskStore = useTaskStore()
const metricsStore = useMetricsStore()

const agentId = route.params.id as string
const agent = computed(() => agentStore.agents[agentId])
const agentTasks = computed(() => taskStore.tasks.filter(t => t.agent === agentId).slice(0, 20))
const metrics = computed(() => metricsStore.getMetrics(agentId))
const loading = ref(false)
const actionLoading = ref<string | null>(null)

const chartData = computed(() => {
  const m = metrics.value
  if (!m || m.length === 0) return null
  return {
    labels: m.map(d => new Date(d.timestamp).toLocaleTimeString()),
    datasets: [
      {
        label: 'Latency (ms)',
        data: m.map(d => d.latency_ms),
        borderColor: '#0ea5e9',
        backgroundColor: 'rgba(14, 165, 233, 0.1)',
        tension: 0.3,
        fill: true,
        pointRadius: 0,
      }
    ]
  }
})

const chartOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: { legend: { display: false } },
  scales: {
    x: { grid: { color: 'rgba(51, 65, 85, 0.5)' }, ticks: { color: '#94a3b8' } },
    y: { grid: { color: 'rgba(51, 65, 85, 0.5)' }, ticks: { color: '#94a3b8' }, beginAtZero: true },
  },
  interaction: { intersect: false, mode: 'index' as const },
}

onMounted(async () => {
  await Promise.all([
    agentStore.fetchAgents(),
    taskStore.fetchTasks(100),
    metricsStore.fetchMetrics(agentId),
  ])
})

async function handleAction(action: 'start' | 'stop' | 'restart') {
  if (!agent.value) return
  actionLoading.value = action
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

function getToolStatusColor(status: string) {
  switch (status) {
    case 'running': return 'bg-blue-500/20 text-blue-400 animate-pulse'
    case 'completed': return 'bg-green-500/20 text-green-400'
    case 'failed': return 'bg-red-500/20 text-red-400'
    default: return 'bg-gray-500/20 text-gray-400'
  }
}

function formatTime(dateString: string) {
  return new Date(dateString).toLocaleString()
}

function formatDuration(start: string, end?: string) {
  const s = new Date(start).getTime()
  const e = end ? new Date(end).getTime() : Date.now()
  const ms = e - s
  if (ms < 1000) return `${ms}ms`
  if (ms < 60000) return `${(ms / 1000).toFixed(1)}s`
  return `${(ms / 60000).toFixed(1)}m`
}

function getTaskStatusColor(status: string) {
  switch (status) {
    case 'completed': return 'badge-healthy'
    case 'running': return 'badge-info'
    case 'failed': return 'badge-unhealthy'
    default: return 'badge-warning'
  }
}
</script>

<template>
  <div v-if="agent" class="space-y-6">
    <!-- Header -->
    <div class="flex items-center justify-between">
      <div>
        <router-link @click="$router.back()" class="text-sm text-dark-muted hover:text-dark-text mb-2 inline-block">
          ← Back to Agents
        </router-link>
        <div class="flex items-center gap-3">
          <h1 class="text-2xl font-bold">{{ agent.name || agent.id }}</h1>
          <span :class="getStatusColor(agent.status)">{{ agent.status }}</span>
        </div>
        <p class="text-dark-muted font-mono mt-1">{{ agent.id }} • Port {{ agent.port }}</p>
      </div>
      <div class="flex gap-2">
        <button
          v-for="action in ['start', 'stop', 'restart']"
          :key="action"
          @click="handleAction(action)"
          :disabled="actionLoading === action || (action === 'start' && agent.bridge_running) || (action === 'stop' && !agent.bridge_running)"
          class="btn btn-secondary"
          :class="action === 'stop' ? 'btn-danger' : action === 'restart' ? 'btn-primary' : ''"
        >
          <svg v-if="actionLoading === action" class="w-4 h-4 animate-spin mr-2" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg>
          {{ action.charAt(0).toUpperCase() + action.slice(1) }}
        </button>
        <router-link :to="{ name: 'messaging', query: { agent: agent.id } }" class="btn btn-primary">
          Send Message
        </router-link>
      </div>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-4 gap-6">
      <!-- Left Column: Info + Goal + Tools -->
      <div class="lg:col-span-1 space-y-6">
        <!-- Info Panel -->
        <div class="card">
          <h3 class="font-semibold mb-4">Details</h3>
          <dl class="space-y-3 text-sm">
            <div class="flex justify-between">
              <dt class="text-dark-muted">Port</dt>
              <dd class="font-mono">{{ agent.port }}</dd>
            </div>
            <div class="flex justify-between">
              <dt class="text-dark-muted">Bridge</dt>
              <dd :class="agent.bridge_running ? 'text-green-400' : 'text-red-400'">
                {{ agent.bridge_running ? 'Running' : 'Stopped' }}
              </dd>
            </div>
            <div class="flex justify-between" v-if="agent.latency_ms">
              <dt class="text-dark-muted">Latency</dt>
              <dd class="font-mono">{{ agent.latency_ms.toFixed(0) }}ms</dd>
            </div>
            <div class="flex justify-between">
              <dt class="text-dark-muted">Last Update</dt>
              <dd>{{ formatTime(agent.last_update) }}</dd>
            </div>
          </dl>
        </div>

        <!-- Active Goal Panel -->
        <div class="card">
          <h3 class="font-semibold mb-4 flex items-center gap-2">
            <svg class="w-5 h-5 text-yellow-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
            Active Goal
          </h3>
          <div v-if="agent.current_goal" class="space-y-3">
            <div class="p-3 rounded-lg border border-yellow-500/30 bg-yellow-500/5">
              <div class="text-yellow-700 text-sm font-medium break-all">{{ agent.current_goal }}</div>
              <div class="flex items-center gap-2 text-xs text-yellow-600 mt-2">
                <span>Status: <span class="font-mono capitalize">{{ agent.goal_status }}</span></span>
              </div>
            </div>
          </div>
          <div v-if="!agent.current_goal" class="text-center py-4 text-dark-muted text-sm">
            <p>No active goal</p>
          </div>
        </div>

        <!-- Active Tools Panel -->
        <div class="card">
          <h3 class="font-semibold mb-4 flex items-center gap-2">
            <svg class="w-5 h-5 text-blue-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2" /></svg>
            Active Tools
          </h3>
          <div v-if="agent.active_tools && agent.active_tools.length > 0" class="space-y-2">
            <div
              v-for="tool in agent.active_tools"
              :key="tool.id"
              class="p-3 rounded-lg border border-dark-border bg-dark-bg-light"
            >
              <div class="flex items-start justify-between gap-3">
                <div class="flex-1 min-w-0">
                  <div class="flex items-center gap-2 mb-1">
                    <span class="font-mono text-xs text-dark-muted">#{{ tool.id }}</span>
                    <span :class="getToolStatusColor(tool.status)">{{ tool.status }}</span>
                  </div>
                  <p class="text-sm font-medium text-dark-text">{{ tool.tool_name }}</p>
                  <p v-if="tool.tool_input" class="text-xs text-dark-muted mt-1 break-all">{{ tool.tool_input }}</p>
                </div>
              </div>
            </div>
          </div>
          <div v-if="!agent.active_tools || agent.active_tools.length === 0" class="text-center py-4 text-dark-muted text-sm">
            <p>No active tools</p>
          </div>
        </div>

        <div class="card" v-if="agent.error">
          <h3 class="font-semibold text-red-400 mb-2">Error</h3>
          <p class="text-sm text-red-300">{{ agent.error }}</p>
        </div>
      </div>

      <!-- Middle Column: Metrics + Thoughts -->
      <div class="lg:col-span-2 space-y-6">
        <!-- Metrics Chart -->
        <div class="card">
          <h3 class="font-semibold mb-4">Latency History</h3>
          <div class="h-64" v-if="chartData">
            <Line :chart-data="chartData" :options="chartOptions" />
          </div>
          <div v-else class="h-64 flex items-center justify-center text-dark-muted">
            No metrics data yet. Metrics are collected every 10 seconds.
          </div>
        </div>

        <!-- Recent Thoughts Panel -->
        <div class="card">
          <h3 class="font-semibold mb-4 flex items-center gap-2">
            <svg class="w-5 h-5 text-purple-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072-7.072 5 5 0 01-7.072 7.072z" /></svg>
            Recent Thoughts
          </h3>
          <div v-if="agent.recent_thoughts && agent.recent_thoughts.length > 0" class="space-y-3 max-h-[400px] overflow-y-auto">
            <div
              v-for="thought in agent.recent_thoughts"
              :key="thought.id"
              class="p-3 rounded-lg border border-dark-border bg-dark-bg-light"
            >
              <div class="flex items-start justify-between gap-3">
                <div class="flex-1 min-w-0">
                  <div class="flex items-center gap-2 mb-1">
                    <span :class="getThoughtTypeColor(thought.thought_type)">{{ thought.thought_type }}</span>
                    <span class="text-xs text-dark-muted">{{ formatTime(thought.timestamp) }}</span>
                  </div>
                  <p class="text-sm text-dark-text whitespace-pre-wrap break-all">{{ thought.thought }}</p>
                </div>
              </div>
            </div>
          </div>
          <div v-if="!agent.recent_thoughts || agent.recent_thoughts.length === 0" class="text-center py-8 text-dark-muted">
            <p>No thoughts recorded</p>
          </div>
        </div>
      </div>

      <!-- Right Column: Recent Tasks -->
      <div class="lg:col-span-1 space-y-6">
        <div class="card">
          <div class="flex items-center justify-between mb-4">
            <h3 class="font-semibold">Recent Tasks</h3>
            <router-link :to="`/tasks?agent=${agentId}`" class="text-sm text-primary-400 hover:underline">View all</router-link>
          </div>
          <div class="space-y-3 max-h-[400px] overflow-y-auto scrollbar-thin">
            <div 
              v-for="task in agentTasks" 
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
                    <span>{{ formatDuration(task.created_at, task.completed_at) }}</span>
                  </div>
                </div>
              </div>
            </div>
            <div v-if="agentTasks.length === 0" class="text-center py-8 text-dark-muted">
              <p>No tasks for this agent yet</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
  <div v-else class="card text-center py-12">
    <svg class="w-16 h-16 mx-auto mb-4 text-dark-muted" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M9.172 16.172a4 4 0 015.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
    </svg>
    <p class="text-dark-muted">Agent not found</p>
    <router-link to="/agents" class="text-primary-400 hover:underline mt-2 inline-block">← Back to Agents</router-link>
  </div>
</template>
