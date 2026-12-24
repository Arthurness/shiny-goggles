// Pinia store for agents

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { api, type Agent, type AgentGoal, type AgentTool, type AgentThought } from '@/api/client'

export const useAgentStore = defineStore('agents', () => {
  const agents = ref<Record<string, Agent>>({})
  const bridgesRunning = ref<string[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  const agentList = computed(() => Object.values(agents.value))
  const healthyAgents = computed(() => agentList.value.filter(a => a.status === 'healthy'))
  const unhealthyAgents = computed(() => agentList.value.filter(a => a.status === 'unhealthy'))

  async function fetchAgents() {
    loading.value = true
    error.value = null
    try {
      const response = await api.getAgents()
      agents.value = response.agents
      bridgesRunning.value = response.bridges_running
    } catch (e) {
      error.value = e instanceof Error ? e.message : 'Failed to fetch agents'
    } finally {
      loading.value = false
    }
  }

  function updateAgent(agent: Agent) {
    agents.value[agent.id] = agent
  }

  function updateAgents(newAgents: Record<string, Agent>) {
    agents.value = { ...agents.value, ...newAgents }
  }

  async function controlBridge(agentId: string, action: 'start' | 'stop' | 'restart') {
    try {
      await api.controlBridge({ action, agent: agentId })
      await fetchAgents() // Refresh after action
    } catch (e) {
      error.value = e instanceof Error ? e.message : `Failed to ${action} bridge`
      throw e
    }
  }

  // ─── Goal actions ───────────────────────────────────────────────────
  async function setGoal(agentId: string, goal: string, status?: string) {
    try {
      const result = await api.setGoal(agentId, goal, status)
      const agent = agents.value[agentId]
      if (agent) {
        agent.current_goal = result.goal
        agent.goal_status = result.status
      }
      return result
    } catch (e) {
      error.value = e instanceof Error ? e.message : 'Failed to set goal'
      throw e
    }
  }

  async function clearGoal(agentId: string) {
    try {
      await api.clearGoal(agentId)
      const agent = agents.value[agentId]
      if (agent) {
        agent.current_goal = undefined
        agent.goal_status = undefined
      }
    } catch (e) {
      error.value = e instanceof Error ? e.message : 'Failed to clear goal'
      throw e
    }
  }

  // ─── Tool actions ───────────────────────────────────────────────────
  async function addTool(agentId: string, toolName: string, toolInput?: string, status?: string) {
    try {
      const result = await api.addTool(agentId, toolName, toolInput, status)
      const agent = agents.value[agentId]
      if (agent) {
        if (!agent.active_tools) agent.active_tools = []
        agent.active_tools.push(result)
      }
      return result
    } catch (e) {
      error.value = e instanceof Error ? e.message : 'Failed to add tool'
      throw e
    }
  }

  async function completeTool(agentId: string, toolId: string, toolOutput?: string, status?: string) {
    try {
      const result = await api.completeTool(agentId, toolId, toolOutput, status)
      const agent = agents.value[agentId]
      if (agent && agent.active_tools) {
        const idx = agent.active_tools.findIndex(t => t.id === toolId)
        if (idx !== -1) {
          agent.active_tools[idx] = result
        }
        // Also update all tools (not just active)
        const allTools = await api.getTools(agentId)
        // We don't store all tools in the agent state, just active ones
      }
      return result
    } catch (e) {
      error.value = e instanceof Error ? e.message : 'Failed to complete tool'
      throw e
    }
  }

  // ─── Thought actions ────────────────────────────────────────────────
  async function addThought(agentId: string, thought: string, thoughtType?: string) {
    try {
      const result = await api.addThought(agentId, thought, thoughtType)
      const agent = agents.value[agentId]
      if (agent) {
        if (!agent.recent_thoughts) agent.recent_thoughts = []
        agent.recent_thoughts.unshift(result)
        // Keep only last 10 in state
        agent.recent_thoughts = agent.recent_thoughts.slice(0, 10)
      }
      return result
    } catch (e) {
      error.value = e instanceof Error ? e.message : 'Failed to add thought'
      throw e
    }
  }

  function isBridgeRunning(agentId: string): boolean {
    return bridgesRunning.value.includes(agentId)
  }

  return {
    agents,
    bridgesRunning,
    loading,
    error,
    agentList,
    healthyAgents,
    unhealthyAgents,
    fetchAgents,
    updateAgent,
    updateAgents,
    controlBridge,
    setGoal,
    clearGoal,
    addTool,
    completeTool,
    addThought,
    isBridgeRunning,
  }
})
