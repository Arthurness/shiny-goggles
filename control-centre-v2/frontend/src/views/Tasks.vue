<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useTaskStore } from '@/stores/tasks'
import { useAgentStore } from '@/stores/agents'

const router = useRouter()
const taskStore = useTaskStore()
const agentStore = useAgentStore()

const statusFilter = ref<string>('')
const agentFilter = ref<string>('')
const loading = ref(false)

const filteredTasks = computed(() => {
  let tasks = taskStore.tasks
  if (statusFilter.value) {
    tasks = tasks.filter(t => t.status === statusFilter.value)
  }
  if (agentFilter.value) {
    tasks = tasks.filter(t => t.agent === agentFilter.value)
  }
  return tasks
})

const statuses = ['queued', 'running', 'completed', 'failed'] as const

onMounted(async () => {
  await Promise.all([
    taskStore.fetchTasks(100),
    agentStore.fetchAgents(),
  ])
})

function getStatusColor(status: string) {
  switch (status) {
    case 'completed': return 'badge-healthy'
    case 'running': return 'badge-info'
    case 'failed': return 'badge-unhealthy'
    default: return 'badge-warning'
  }
}

function getPriorityColor(priority: string) {
  switch (priority) {
    case 'critical': return 'badge-unhealthy'
    case 'high': return 'badge-warning'
    case 'low': return 'badge-info'
    default: return 'badge'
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

function clearFilters() {
  statusFilter.value = ''
  agentFilter.value = ''
}
</script>

<template>
  <div class="space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold">Tasks</h1>
      <button @click="clearFilters" class="btn btn-secondary text-sm" v-if="statusFilter || agentFilter">
        Clear Filters
      </button>
    </div>

    <!-- Filters -->
    <div class="card flex flex-wrap gap-4">
      <div class="flex-1 min-w-[200px]">
        <label class="block text-sm text-dark-muted mb-1">Status</label>
        <select v-model="statusFilter" class="input">
          <option value="">All Statuses</option>
          <option v-for="s in statuses" :key="s" :value="s">{{ s }}</option>
        </select>
      </div>
      <div class="flex-1 min-w-[200px]">
        <label class="block text-sm text-dark-muted mb-1">Agent</label>
        <select v-model="agentFilter" class="input">
          <option value="">All Agents</option>
          <option v-for="a in agentStore.agentList" :key="a.id" :value="a.id">{{ a.name || a.id }}</option>
        </select>
      </div>
    </div>

    <!-- Tasks Table -->
    <div class="card overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full">
          <thead>
            <tr class="text-left text-sm text-dark-muted border-b border-dark-border">
              <th class="pb-3 px-4">ID</th>
              <th class="pb-3 px-4">Status</th>
              <th class="pb-3 px-4">Priority</th>
              <th class="pb-3 px-4">Agent</th>
              <th class="pb-3 px-4">Prompt</th>
              <th class="pb-3 px-4">Created</th>
              <th class="pb-3 px-4">Duration</th>
              <th class="pb-3 px-4"></th>
            </tr>
          </thead>
          <tbody class="divide-y divide-dark-border">
            <tr 
              v-for="task in filteredTasks" 
              :key="task.id"
              class="hover:bg-dark-border/50 transition-colors cursor-pointer"
              @click="$router.push(`/tasks/${task.id}`)"
            >
              <td class="py-3 px-4 font-mono text-sm text-dark-muted">#{{ task.id }}</td>
              <td class="py-3 px-4">
                <span :class="getStatusColor(task.status)">{{ task.status }}</span>
              </td>
              <td class="py-3 px-4">
                <span :class="getPriorityColor(task.priority)">{{ task.priority }}</span>
              </td>
              <td class="py-3 px-4 text-sm">{{ task.agent }}</td>
              <td class="py-3 px-4 text-sm text-dark-text max-w-md truncate">{{ task.prompt }}</td>
              <td class="py-3 px-4 text-sm text-dark-muted">{{ formatTime(task.created_at) }}</td>
              <td class="py-3 px-4 text-sm text-dark-muted">{{ formatDuration(task.created_at, task.completed_at) }}</td>
              <td class="py-3 px-4">
                <svg class="w-4 h-4 text-dark-muted" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
                </svg>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="filteredTasks.length === 0" class="text-center py-12 text-dark-muted">
        <svg class="w-12 h-12 mx-auto mb-2 opacity-50" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
        </svg>
        <p>No tasks found</p>
      </div>
    </div>
  </div>
</template>