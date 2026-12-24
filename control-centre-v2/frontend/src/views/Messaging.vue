<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute } from 'vue-router'
import { useAgentStore } from '@/stores/agents'
import { useTaskStore } from '@/stores/tasks'
import { useWsStore } from '@/stores/websocket'
import { api, type Agent, type AgentTool, type AgentThought } from '@/api/client'

const route = useRoute()
const agentStore = useAgentStore()
const taskStore = useTaskStore()
const wsStore = useWsStore()

const selectedAgent = ref<string | null>(route.query.agent as string || null)
const messageInput = ref('')
const sending = ref(false)
const toolInput = ref('')
thoughtInput = ref('')
thoughtType = ref('reasoning')

const selectedAgentObj = computed(() => {
  if (!selectedAgent.value) return null
  return agentStore.agents[selectedAgent.value]
})

const agentGoals = computed(() => {
  if (!selectedAgent.value) return null
  return agentStore.agents[selectedAgent.value]?.current_goal || null
})

const agentTools = computed(() => {
  if (!selectedAgent.value) return []
  return (agentStore.agents[selectedAgent.value]?.active_tools || []).filter((t: any) => t.status === 'running')
})

const allAgentTools = computed(() => {
  if (!selectedAgent.value) return []
  return agentStore.agents[selectedAgent.value]?.active_tools || []
})

const agentThoughts = computed(() => {
  if (!selectedAgent.value) return []
  return agentStore.agents[selectedAgent.value]?.recent_thoughts || []
})

const agentMessages = computed(() => {
  if (!selectedAgent.value) return []
  return taskStore.tasks
    .filter(t => t.agent === selectedAgent.value && t.is_message)
    .sort((a: any, b: any) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime())
})

onMounted(async () => {
  await agentStore.fetchAgents()
  await wsStore.connect()
  await taskStore.fetchTasks(100)
})

function selectAgent(agentId: string) {
  selectedAgent.value = agentId
}

async function sendMessage() {
  if (!messageInput.value.trim() || !selectedAgent.value) return
  sending.value = true
  try {
    await api.sendMessage({
      agent: selectedAgent.value!,
      message: messageInput.value,
    })
    messageInput.value = ''
    await taskStore.fetchTasks(100)
  } catch (e) {
    alert('Failed to send message: ' + (e instanceof Error ? e.message : String(e)))
  } finally {
    sending.value = false
  }
}

async function addTool() {
  if (!toolInput.value.trim() || !selectedAgent.value) return
  try {
    await agentStore.addTool(selectedAgent.value!, toolInput.value)
    toolInput.value = ''
    await agentStore.fetchAgents()
  } catch (e) {
    alert('Failed to add tool: ' + (e instanceof Error ? e.message : String(e)))
  }
}

async function completeTool(tool: any) {
  try {
    await agentStore.completeTool(selectedAgent.value!, tool.id, undefined, 'completed')
    await agentStore.fetchAgents()
  } catch (e) {
    alert('Failed to complete tool: ' + (e instanceof Error ? e.message : String(e)))
  }
}

async function addThought() {
  if (!thoughtInput.value.trim() || !selectedAgent.value) return
  try {
    await agentStore.addThought(selectedAgent.value!, thoughtInput.value, thoughtType.value)
    thoughtInput.value = ''
    await agentStore.fetchAgents()
  } catch (e) {
    alert('Failed to add thought: ' + (e instanceof Error ? e.message : String(e)))
  }
}

async function setGoal() {
  if (!selectedAgent.value) return
  const goal = prompt('Enter the active goal for this agent:')
  if (goal) {
    try {
      await agentStore.setGoal(selectedAgent.value!, goal, 'active')
      await agentStore.fetchAgents()
    } catch (e) {
      alert('Failed to set goal: ' + (e instanceof Error ? e.message : String(e)))
    }
  }
}

function getStatusColor(status: string) {
  switch (status) {
    case 'healthy': return 'bg-green-500/20 text-green-400 border-green-500/30'
    case 'unhealthy': return 'bg-red-500/20 text-red-400 border-red-500/30'
    case 'stopped': return 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30'
    default: return 'bg-blue-500/20 text-blue-400 border-blue-500/30'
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

function getThoughtTypeColor(type: string) {
  switch (type) {
    case 'reasoning': return 'bg-purple-500/20 text-purple-400'
    case 'observation': return 'bg-blue-500/20 text-blue-400'
    case 'decision': return 'bg-green-500/20 text-green-400'
    case 'plan': return 'bg-yellow-500/20 text-yellow-400'
    default: return 'bg-gray-500/20 text-gray-400'
  }
}

function formatTime(dateString: string) {
  return new Date(dateString).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}
</script>

<template>
  <div class="space-y-6">
    <!-- Header -->
    <div class="flex items-center justify-between">
      <div>
        <h1 class="text-2xl font-bold">Agent Messaging</h1>
        <p class="text-dark-muted">Send messages to agents and monitor their goals, tools, and thoughts in real time.</p>
      </div>
      <div class="flex gap-2">
        <button
          @click="setGoal"
          class="btn btn-secondary"
          :disabled="!selectedAgent"
        >
          <svg class="w-4 h-4 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 6V4m0 2a2 2 0 100 4m0-4a2 2 0 110 4m-6 8a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4m6 6v10m6-2a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4" /></svg>
          Set Goal
        </button>
      </div>
    </div>

    <!-- Agent Selector -->
    <div class="card">
      <div class="flex items-center justify-between mb-4">
        <h3 class="font-semibold">Select Agent</h3>
        <span class="text-xs text-dark-muted">{{ agentStore.agentList.length }} agents online</span>
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3">
        <button
          v-for="agent in agentStore.agentList"
          :key="agent.id"
          @click="selectAgent(agent.id)"
          :class="
            'p-3 rounded-lg border transition-all flex flex-col items-center gap-2 cursor-pointer' +
            (selectedAgent.value === agent.id
              ? 'border-primary-500 bg-primary-500/10'
              : 'border-dark-border hover:border-dark-text hover:bg-dark-bg-hover')
          "
        >
          <span :class="getStatusColor(agent.status)">{{ agent.status }}</span>
          <div class="flex items-center gap-1">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z" /></svg>
            <span class="font-medium text-dark-text">{{ agent.name || agent.id }}</span>
          </div>
          <span class="text-xs text-dark-muted font-mono">{{ agent.id }}</span>
        </button>
      </div>
    </div>

    <!-- Agent Messaging Panel -->
    <div v-if="selectedAgent && selectedAgentObj" class="grid grid-cols-1 lg:grid-cols-3 gap-6">
      
      <!-- Left: Chat + Message Input -->
      <div class="lg:col-span-2 space-y-6">
        <div class="card">
          <div class="flex items-center justify-between mb-4">
            <div>
              <h3 class="font-semibold">{{ selectedAgentObj.name || selectedAgentObj.id }}</h3>
              <p class="text-xs text-dark-muted">Port {{ selectedAgentObj.port }} • {{ selectedAgentObj.status }}</p>
            </div>
            <span :class="getStatusColor(selectedAgentObj.status)">{{ selectedAgentObj.status }}</span>
          </div>

          <!-- Active Goal Panel -->
          <div v-if="agentGoals" class="mb-4 p-4 rounded-lg border border-yellow-500/30 bg-yellow-500/5">
            <div class="flex items-start gap-3 mb-2">
              <svg class="w-5 h-5 text-yellow-400 mt-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
              <div>
                <div class="font-semibold text-yellow-800">Active Goal</div>
                <div class="text-yellow-700 text-sm">{{ agentGoals.goal }}</div>
              </div>
            </div>
            <div class="flex items-center gap-2 text-xs text-yellow-600 mt-2">
              <span>Status: <span class="font-mono">{{ agentGoals.status }}</span></span>
              <span v-if="agentGoals.updated_at">• {{ formatTime(agentGoals.updated_at) }}</span>
            </div>
          </div>
          <div v-if="!agentGoals" class="mb-4 p-4 rounded-lg border border-dark-border bg-dark-bg-hover text-center">
            <p class="text-dark-muted text-sm">No active goal set for this agent.</p>
          </div>

          <!-- Message History -->
          <div class="flex-1 min-h-[300px] max-h-[500px] overflow-y-auto space-y-4 p-4 bg-dark-bg-light rounded-lg border border-dark-border">
            <div v-for="msg in agentMessages" :key="msg.id" class="p-3 rounded-lg border border-dark-border/50">
              <div class="flex items-start justify-between gap-3">
                <div class="flex-1 min-w-0">
                  <div class="flex items-center gap-2 mb-1">
                    <span class="font-mono text-xs text-dark-muted">#{{ msg.id }}</span>
                    <span class="text-xs text-primary-400">You → Agent</span>
                    <span class="text-xs text-dark-muted">{{ formatTime(msg.created_at) }}</span>
                  </div>
                  <p class="text-sm text-dark-text whitespace-pre-wrap">{{ msg.prompt }}</p>
                  <div v-if="msg.result" class="mt-2 pt-2 border-t border-dark-border/30">
                    <p class="text-xs text-dark-muted mb-1">Agent Response:</p>
                    <p class="text-sm text-dark-text whitespace-pre-wrap line-clamp-3">{{ msg.result }}</p>
                  </div>
                  <span v-if="msg.error" class="text-xs text-red-400">Error: {{ msg.error }}</span>
                </div>
                <span :class="getStatusColor(msg.status)">{{ msg.status }}</span>
              </div>
            </div>
            <div v-if="agentMessages.length === 0" class="text-center py-8 text-dark-muted">
              <p>No messages yet. Send your first message below.</p>
            </div>
          </div>

          <!-- Send Message -->
          <div class="p-4 border-t border-dark-border">
            <div class="flex gap-2">
              <input
                v-model="messageInput"
                @keyup.enter="sendMessage"
                placeholder="Type a message to send to this agent..."
                class="flex-1 px-4 py-2 rounded-lg border dark-border bg-white text-dark-text focus:outline-none focus:border-primary-500 focus:ring-1 focus:ring-primary-500"
              />
              <button
                @click="sendMessage"
                :disabled="sending || !messageInput.trim()"
                class="btn btn-primary px-6"
              >
                <svg v-if="sending" class="w-4 h-4 animate-spin mr-2" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg>
                Send
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- Right: Goal, Tools, Thoughts -->
      <div class="lg:col-span-1 space-y-6">
        
        <!-- Goal Panel -->
        <div class="card">
          <h3 class="font-semibold mb-4 flex items-center gap-2">
            <svg class="w-5 h-5 text-yellow-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
            Active Goal
          </h3>
          <div v-if="agentGoals" class="space-y-3">
            <div class="p-3 rounded-lg border border-yellow-500/30 bg-yellow-500/5">
              <div class="text-yellow-700 text-sm font-medium">{{ agentGoals.goal }}</div>
              <div class="flex items-center gap-2 text-xs text-yellow-600 mt-2">
                <span>Status: <span class="font-mono capitalize">{{ agentGoals.status }}</span></span>
                <span v-if="agentGoals.updated_at">• {{ formatTime(agentGoals.updated_at) }}</span>
              </div>
            </div>
          </div>
          <div v-if="!agentGoals" class="text-center py-4 text-dark-muted text-sm">
            <p>No active goal</p>
            <button @click="setGoal" class="btn btn-secondary mt-2 text-xs px-3 py-1">Set Goal</button>
          </div>
        </div>

        <!-- Active Tools Panel -->
        <div class="card">
          <h3 class="font-semibold mb-4 flex items-center gap-2">
            <svg class="w-5 h-5 text-blue-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2" /></svg>
            Active Tools
          </h3>
          <div v-if="agentTools.length > 0" class="space-y-2">
            <div
              v-for="tool in agentTools"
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
                <button
                  @click="completeTool(tool)"
                  class="btn btn-success text-xs px-2 py-1"
                >
                  Complete
                </button>
              </div>
            </div>
          </div>
          <div v-if="agentTools.length === 0" class="text-center py-4 text-dark-muted text-sm">
            <p>No active tools</p>
          </div>
          <div class="pt-4 border-t border-dark-border">
            <div class="flex gap-2">
              <input
                v-model="toolInput"
                @keyup.enter="addTool"
                placeholder="Tool name (e.g., read_file, write_code)..."
                class="flex-1 px-3 py-2 rounded-lg border dark-border bg-white text-dark-text focus:outline-none focus:border-primary-500 text-xs"
              />
              <button
                @click="addTool"
                :disabled="!toolInput.trim()"
                class="btn btn-primary text-xs px-3"
              >
                Add Tool
              </button>
            </div>
          </div>
        </div>

        <!-- Recent Thoughts Panel -->
        <div class="card">
          <h3 class="font-semibold mb-4 flex items-center gap-2">
            <svg class="w-5 h-5 text-purple-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072-7.072 5 5 0 01-7.072 7.072z" /></svg>
            Recent Thoughts
          </h3>
          <div v-if="agentThoughts.length > 0" class="space-y-3 max-h-[300px] overflow-y-auto">
            <div
              v-for="thought in agentThoughts"
              :key="thought.id"
              class="p-3 rounded-lg border border-dark-border bg-dark-bg-light"
            >
              <div class="flex items-start justify-between gap-3">
                <div class="flex-1 min-w-0">
                  <div class="flex items-center gap-2 mb-1">
                    <span :class="getThoughtTypeColor(thought.thought_type)">{{ thought.thought_type }}</span>
                    <span class="text-xs text-dark-muted">{{ formatTime(thought.timestamp) }}</span>
                  </div>
                  <p class="text-sm text-dark-text whitespace-pre-wrap">{{ thought.thought }}</p>
                </div>
              </div>
            </div>
          </div>
          <div v-if="agentThoughts.length === 0" class="text-center py-4 text-dark-muted text-sm">
            <p>No thoughts recorded</p>
          </div>
          <div class="pt-4 border-t border-dark-border">
            <div class="space-y-2">
              <input
                v-model="thoughtInput"
                @keyup.enter="addThought"
                placeholder="Record a thought..."
                class="w-full px-3 py-2 rounded-lg border dark-border bg-white text-dark-text focus:outline-none focus:border-primary-500 text-xs"
              />
              <select
                v-model="thoughtType"
                class="w-full px-3 py-2 rounded-lg border dark-border bg-white text-dark-text focus:outline-none focus:border-primary-500 text-xs"
              >
                <option value="reasoning">Reasoning</option>
                <option value="observation">Observation</option>
                <option value="decision">Decision</option>
                <option value="plan">Plan</option>
              </select>
              <button
                @click="addThought"
                :disabled="!thoughtInput.trim()"
                class="btn btn-primary w-full text-xs"
              >
                Record Thought
              </button>
            </div>
          </div>
        </div>

      </div>
    </div>

    <div v-if="!selectedAgent" class="card text-center py-16">
      <svg class="w-20 h-20 mx-auto mb-4 text-dark-muted" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
      </svg>
      <p class="text-dark-muted text-lg">Select an agent to start messaging</p>
    </div>
  </div>
</template>
