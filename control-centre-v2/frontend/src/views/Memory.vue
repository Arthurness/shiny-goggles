<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { api, type MemoryResult } from '@/api/client'

const query = ref('')
const scope = ref<'all' | 'org' | 'project' | 'agent'>('all')
const agentFilter = ref('')
const limit = ref(20)
const loading = ref(false)
const results = ref<MemoryResult[]>([])
const error = ref<string | null>(null)

const scopes = [
  { value: 'all', label: 'All' },
  { value: 'org', label: 'Organization' },
  { value: 'project', label: 'Project' },
  { value: 'agent', label: 'Agent' },
] as const

async function search() {
  if (!query.value.trim()) return
  loading.value = true
  error.value = null
  try {
    const response = await api.searchMemory({
      query: query.value,
      scope: scope.value,
      agent_id: scope.value === 'agent' ? agentFilter.value : undefined,
      limit: limit.value,
    })
    results.value = response.results
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Search failed'
  } finally {
    loading.value = false
  }
}

function formatScope(scope: string) {
  const labels: Record<string, string> = {
    org: 'Organization',
    project: 'Project',
    agent: 'Agent',
  }
  return labels[scope] || scope
}
</script>

<template>
  <div class="space-y-6">
    <h1 class="text-2xl font-bold">Memory Search</h1>

    <!-- Search Form -->
    <div class="card space-y-4">
      <div class="flex gap-4 flex-wrap">
        <div class="flex-1 min-w-[300px]">
          <label class="block text-sm text-dark-muted mb-1">Search Query</label>
          <input
            v-model="query"
            @keyup.enter="search"
            placeholder="Enter search terms..."
            class="input"
          />
        </div>
        <div class="min-w-[150px]">
          <label class="block text-sm text-dark-muted mb-1">Scope</label>
          <select v-model="scope" class="input" @change="search">
            <option v-for="s in scopes" :key="s.value" :value="s.value">{{ s.label }}</option>
          </select>
        </div>
        <div v-if="scope === 'agent'" class="min-w-[150px]">
          <label class="block text-sm text-dark-muted mb-1">Agent</label>
          <select v-model="agentFilter" class="input" @change="search">
            <option value="opencode">OpenCode</option>
            <option value="aider">Aider</option>
            <option value="pi">Pi</option>
            <option value="deepseek-harness">DeepSeek Harness</option>
            <option value="cline">Cline</option>
          </select>
        </div>
        <div class="min-w-[100px] flex items-end">
          <button @click="search" :disabled="loading || !query.trim()" class="btn btn-primary w-full">
            <svg v-if="loading" class="w-4 h-4 animate-spin mr-2" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg>
            Search
          </button>
        </div>
      </div>

      <div class="flex items-center gap-4 text-sm text-dark-muted">
        <span>Limit:</span>
        <input type="number" v-model.number="limit" min="1" max="100" class="input w-24" />
      </div>
    </div>

    <!-- Results -->
    <div class="card" v-if="results.length > 0">
      <div class="flex items-center justify-between mb-4">
        <h3 class="font-semibold">{{ results.length }} result(s) found</h3>
      </div>
      <div class="space-y-4">
        <div 
          v-for="(result, index) in results" 
          :key="index"
          class="card-hover p-4 border border-dark-border rounded-lg"
        >
          <div class="flex items-start justify-between gap-4 mb-2">
            <div class="flex-1 min-w-0">
              <div class="flex items-center gap-2 text-sm">
                <span class="badge badge-info">{{ formatScope(result.scope) }}</span>
                <span class="text-dark-muted font-mono">{{ result.file }}</span>
                <span class="text-dark-muted">line {{ result.line }}</span>
              </div>
            </div>
          </div>
          <pre class="whitespace-pre-wrap text-sm bg-dark-bg p-3 rounded-lg max-h-60 overflow-y-auto"><code>{{ result.snippet }}</code></pre>
        </div>
      </div>
    </div>

    <div v-else-if="error" class="card border-red-500/30 bg-red-500/5">
      <div class="flex items-center gap-2 text-red-400">
        <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" /></svg>
        <span>{{ error }}</span>
      </div>
    </div>

    <div v-else class="card text-center py-12">
      <svg class="w-16 h-16 mx-auto mb-4 text-dark-muted" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
      </svg>
      <p class="text-dark-muted">Enter a search query to find memories</p>
    </div>
  </div>
</template>