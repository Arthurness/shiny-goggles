<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useTaskStore } from '@/stores/tasks'

const route = useRoute()
const router = useRouter()
const taskStore = useTaskStore()

const taskId = route.params.id as string
const task = computed(() => taskStore.tasks.find(t => t.id === taskId))
const loading = ref(false)

onMounted(async () => {
  if (!task.value) {
    await taskStore.fetchTasks(200)
  }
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
</script>

<template>
  <div v-if="task" class="space-y-6 max-w-4xl">
    <!-- Header -->
    <div class="flex items-start justify-between">
      <div>
        <router-link @click="$router.back()" class="text-sm text-dark-muted hover:text-dark-text mb-2 inline-block">
          ← Back to Tasks
        </router-link>
        <div class="flex items-center gap-3 flex-wrap">
          <span class="font-mono text-dark-muted">#{{ task.id }}</span>
          <span :class="getStatusColor(task.status)">{{ task.status }}</span>
          <span :class="getPriorityColor(task.priority)">{{ task.priority }}</span>
        </div>
        <p class="text-dark-muted mt-1">{{ task.agent }} • {{ formatTime(task.created_at) }}</p>
      </div>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <!-- Main Content -->
      <div class="lg:col-span-2 space-y-6">
        <!-- Prompt -->
        <div class="card">
          <h3 class="font-semibold mb-3">Prompt</h3>
          <div class="prose prose-dark max-w-none">
            <pre class="whitespace-pre-wrap text-sm bg-dark-bg p-4 rounded-lg"><code>{{ task.prompt }}</code></pre>
          </div>
        </div>

        <!-- Result / Error -->
        <div class="card" v-if="task.result || task.error">
          <h3 class="font-semibold mb-3">{{ task.error ? 'Error' : 'Result' }}</h3>
          <div class="prose prose-dark max-w-none">
            <pre v-if="task.error" class="whitespace-pre-wrap text-sm bg-red-500/10 p-4 rounded-lg text-red-300"><code>{{ task.error }}</code></pre>
            <pre v-else class="whitespace-pre-wrap text-sm bg-dark-bg p-4 rounded-lg"><code>{{ task.result }}</code></pre>
          </div>
        </div>

        <!-- Context ID -->
        <div class="card">
          <h3 class="font-semibold mb-3">Context</h3>
          <dl class="space-y-2 text-sm">
            <div class="flex justify-between">
              <dt class="text-dark-muted">Context ID</dt>
              <dd class="font-mono text-sm break-all">{{ task.context_id }}</dd>
            </div>
            <div class="flex justify-between">
              <dt class="text-dark-muted">Created</dt>
              <dd>{{ formatTime(task.created_at) }}</dd>
            </div>
            <div class="flex justify-between" v-if="task.started_at">
              <dt class="text-dark-muted">Started</dt>
              <dd>{{ formatTime(task.started_at) }}</dd>
            </div>
            <div class="flex justify-between" v-if="task.completed_at">
              <dt class="text-dark-muted">Completed</dt>
              <dd>{{ formatTime(task.completed_at) }}</dd>
            </div>
            <div class="flex justify-between" v-if="task.completed_at">
              <dt class="text-dark-muted">Duration</dt>
              <dd class="font-mono">{{ formatDuration(task.created_at, task.completed_at) }}</dd>
            </div>
          </dl>
        </div>
      </div>

      <!-- Sidebar -->
      <div class="space-y-6">
        <div class="card">
          <h3 class="font-semibold mb-3">Actions</h3>
          <div class="space-y-2">
            <button 
              class="btn btn-secondary w-full justify-start"
              @click="navigator.clipboard.writeText(task.prompt)"
            >
              <svg class="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 5H6a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2v-1M8 5a2 2 0 012-2h10a2 2 0 012 2v12a2 2 0 01-2 2H6a2 2 0 01-2-2v-1m0-4h10a2 2 0 012 2v12a2 2 0 01-2 2H6a2 2 0 01-2-2V5a2 2 0 012-2h10z" /></svg>
              Copy Prompt
            </button>
            <button 
              v-if="task.result"
              class="btn btn-secondary w-full justify-start"
              @click="navigator.clipboard.writeText(task.result)"
            >
              <svg class="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 5H6a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2v-1M8 5a2 2 0 012-2h10a2 2 0 012 2v12a2 2 0 01-2 2H6a2 2 0 01-2-2v-1m0-4h10a2 2 0 012-2h10a2 2 0 012 2v12a2 2 0 01-2 2H6a2 2 0 01-2-2V5a2 2 0 012-2h10z" /></svg>
              Copy Result
            </button>
            <button 
              v-if="task.error"
              class="btn btn-danger w-full justify-start"
              @click="navigator.clipboard.writeText(task.error)"
            >
              <svg class="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 5H6a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2v-1M8 5a2 2 0 012-2h10a2 2 0 012 2v12a2 2 0 01-2 2H6a2 2 0 01-2-2v-1m0-4h10a2 2 0 012-2h10a2 2 0 012 2v12a2 2 0 01-2 2H6a2 2 0 01-2-2V5a2 2 0 012-2h10z" /></svg>
              Copy Error
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>

  <div v-else class="card text-center py-12">
    <svg class="w-16 h-16 mx-auto mb-4 text-dark-muted" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M9.172 16.172a4 4 0 015.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
    </svg>
    <p class="text-dark-muted">Task not found</p>
    <router-link to="/tasks" class="text-primary-400 hover:underline mt-2 inline-block">← Back to Tasks</router-link>
  </div>
</template>