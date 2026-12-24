// Pinia store for WebSocket connection

import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api, type WebSocketMessage, type Agent, type Task } from '@/api/client'
import { useAgentStore } from './agents'
import { useTaskStore } from './tasks'
import { useMetricsStore } from './metrics'

export const useWsStore = defineStore('websocket', () => {
  const connected = ref(false)
  const connecting = ref(false)
  const error = ref<string | null>(null)

  async function connect() {
    if (connected.value || connecting.value) return
    
    connecting.value = true
    error.value = null
    
    try {
      await api.connect()
      connected.value = true
      setupHandlers()
    } catch (e) {
      error.value = e instanceof Error ? e.message : 'WebSocket connection failed'
      connected.value = false
    } finally {
      connecting.value = false
    }
  }

  function disconnect() {
    api.disconnect()
    connected.value = false
  }

  function setupHandlers() {
    // Agent updates
    api.on('agents_update', (payload: Record<string, Agent>) => {
      const agentStore = useAgentStore()
      agentStore.updateAgents(payload)
    })

    // Task events
    api.on('task_created', (payload: Task) => {
      const taskStore = useTaskStore()
      taskStore.tasks.unshift(payload)
    })

    api.on('task_update', (payload: { id: string; status: string }) => {
      const taskStore = useTaskStore()
      const task = taskStore.tasks.find(t => t.id === payload.id)
      if (task) {
        task.status = payload.status as any
        if (payload.status === 'running') task.started_at = new Date().toISOString()
      }
    })

    api.on('task_completed', (payload: { id: string; result: string }) => {
      const taskStore = useTaskStore()
      const task = taskStore.tasks.find(t => t.id === payload.id)
      if (task) {
        task.status = 'completed'
        task.completed_at = new Date().toISOString()
        task.result = payload.result
      }
    })

    api.on('task_failed', (payload: { id: string; error: string }) => {
      const taskStore = useTaskStore()
      const task = taskStore.tasks.find(t => t.id === payload.id)
      if (task) {
        task.status = 'failed'
        task.completed_at = new Date().toISOString()
        task.error = payload.error
      }
    })

    // Goal updates
    api.on('goal_updated', (payload: { agent_id: string; goal?: string; status?: string }) => {
      const agentStore = useAgentStore()
      const agent = agentStore.agents[payload.agent_id]
      if (agent) {
        agent.current_goal = payload.goal
        agent.goal_status = payload.status
      }
    })

    // Tool events
    api.on('tool_started', (payload: { id: string; agent_id: string; tool_name: string; tool_input?: string; status: string; started_at: string }) => {
      const agentStore = useAgentStore()
      const agent = agentStore.agents[payload.agent_id]
      if (agent) {
        if (!agent.active_tools) agent.active_tools = []
        agent.active_tools.push(payload)
      }
    })

    api.on('tool_completed', (payload: { id: string; agent_id: string; status: string; tool_output?: string; completed_at: string }) => {
      const agentStore = useAgentStore()
      const agent = agentStore.agents[payload.agent_id]
      if (agent && agent.active_tools) {
        const idx = agent.active_tools.findIndex(t => t.id === payload.id)
        if (idx !== -1) {
          agent.active_tools[idx] = { ...agent.active_tools[idx], ...payload }
        }
      }
    })

    // Thought events
    api.on('thought_added', (payload: { id: string; agent_id: string; thought: string; thought_type: string; timestamp: string }) => {
      const agentStore = useAgentStore()
      const agent = agentStore.agents[payload.agent_id]
      if (agent) {
        if (!agent.recent_thoughts) agent.recent_thoughts = []
        agent.recent_thoughts.unshift(payload)
        // Keep only last 10 in state
        agent.recent_thoughts = agent.recent_thoughts.slice(0, 10)
      }
    })

    // Metrics
    api.on('metric', (payload: { agent_id: string; metric: any }) => {
      const metricsStore = useMetricsStore()
      metricsStore.addMetric(payload.agent_id, payload.metric)
    })
  }

  return {
    connected,
    connecting,
    error,
    connect,
    disconnect,
  }
})
