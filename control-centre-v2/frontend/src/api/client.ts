// API client for Control Centre v2

const API_BASE = '/api'
const WS_BASE = 'ws://' + window.location.host + '/ws'

class ApiClient {
  private ws: WebSocket | null = null
  private messageHandlers: Map<string, (payload: any) => void> = new Map()
  private reconnectAttempts = 0
  private maxReconnectAttempts = 10
  private reconnectDelay = 1000

  // ─── REST API ────────────────────────────────────────────────────────────
  async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const response = await fetch(`${API_BASE}${endpoint}`, {
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
      ...options,
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Unknown error' }))
      throw new Error(error.detail || `HTTP ${response.status}`)
    }

    return response.json()
  }

  // Agents
  async getAgents(): Promise<{ agents: Record<string, Agent>; bridges_running: string[] }> {
    return this.request('/agents')
  }

  async getAgent(agentId: string): Promise<Agent> {
    return this.request(`/agents/${agentId}`)
  }

  async controlBridge(control: BridgeControl): Promise<{ success: boolean; agent: string; action: string }> {
    return this.request('/bridge/control', {
      method: 'POST',
      body: JSON.stringify(control),
    })
  }

  // Tasks
  async createTask(task: TaskCreate): Promise<Task> {
    return this.request('/tasks', {
      method: 'POST',
      body: JSON.stringify(task),
    })
  }

  async getTasks(limit = 50, status?: string): Promise<{ tasks: Task[] }> {
    const params = new URLSearchParams({ limit: limit.toString() })
    if (status) params.append('status', status)
    return this.request(`/tasks?${params.toString()}`)
  }

  async getTask(taskId: string): Promise<Task> {
    return this.request(`/tasks/${taskId}`)
  }

  // ─── Messaging ──────────────────────────────────────────────────────────
  async sendMessage(msg: MessageSend): Promise<Task> {
    return this.request('/messages', {
      method: 'POST',
      body: JSON.stringify(msg),
    })
  }

  // ─── Goals ─────────────────────────────────────────────────────────────
  async getGoal(agentId: string): Promise<AgentGoal> {
    return this.request(`/agents/${agentId}/goal`)
  }

  async setGoal(agentId: string, goal: string, status?: string): Promise<AgentGoal> {
    return this.request(`/agents/${agentId}/goal`, {
      method: 'POST',
      body: JSON.stringify({ agent_id: agentId, goal, status }),
    })
  }

  async clearGoal(agentId: string): Promise<{ success: boolean }> {
    return this.request(`/agents/${agentId}/goal`, {
      method: 'DELETE',
    })
  }

  // ─── Tools ─────────────────────────────────────────────────────────────
  async getTools(agentId: string): Promise<{ tools: AgentTool[] }> {
    return this.request(`/agents/${agentId}/tools`)
  }

  async addTool(agentId: string, toolName: string, toolInput?: string, status?: string): Promise<AgentTool> {
    return this.request(`/agents/${agentId}/tools`, {
      method: 'POST',
      body: JSON.stringify({ agent_id: agentId, tool_name: toolName, tool_input: toolInput, status }),
    })
  }

  async completeTool(agentId: string, toolId: string, toolOutput?: string, status?: string): Promise<AgentTool> {
    return this.request(`/agents/${agentId}/tools/${toolId}/complete`, {
      method: 'POST',
      body: JSON.stringify({ tool_id: toolId, tool_output: toolOutput, status }),
    })
  }

  // ─── Thoughts ──────────────────────────────────────────────────────────
  async getThoughts(agentId: string): Promise<{ thoughts: AgentThought[] }> {
    return this.request(`/agents/${agentId}/thoughts`)
  }

  async addThought(agentId: string, thought: string, thoughtType?: string): Promise<AgentThought> {
    return this.request(`/agents/${agentId}/thoughts`, {
      method: 'POST',
      body: JSON.stringify({ agent_id: agentId, thought, thought_type: thoughtType }),
    })
  }

  // Metrics
  async getMetrics(agentId: string, limit = 100): Promise<{ metrics: Metric[] }> {
    return this.request(`/metrics/${agentId}?limit=${limit}`)
  }

  // System
  async getSystemStatus(): Promise<SystemStatus> {
    return this.request('/system/status')
  }

  // Memory
  async searchMemory(query: { query: string; scope: string; agent_id?: string; limit: number }): Promise<{ results: MemoryResult[] }> {
    return this.request('/memory/search', {
      method: 'POST',
      body: JSON.stringify(query),
    })
  }

  // ─── WebSocket ───────────────────────────────────────────────────────────
  connect(): Promise<void> {
    return new Promise((resolve, reject) => {
      if (this.ws?.readyState === WebSocket.OPEN) {
        resolve()
        return
      }

      this.ws = new WebSocket(WS_BASE)

      this.ws.onopen = () => {
        console.log('WebSocket connected')
        this.reconnectAttempts = 0
        this.send({ type: 'ping' })
        resolve()
      }

      this.ws.onmessage = (event) => {
        try {
          const message: WebSocketMessage = JSON.parse(event.data)
          this.handleMessage(message)
        } catch (e) {
          console.error('Failed to parse WS message:', e)
        }
      }

      this.ws.onclose = () => {
        console.log('WebSocket disconnected')
        this.attemptReconnect()
      }

      this.ws.onerror = (error) => {
        console.error('WebSocket error:', error)
        if (this.reconnectAttempts === 0) {
          reject(error)
        }
      }
    })
  }

  private attemptReconnect() {
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      console.error('Max reconnect attempts reached')
      return
    }

    this.reconnectAttempts++
    const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1)
    console.log(`Reconnecting in ${delay}ms (attempt ${this.reconnectAttempts})`)
    setTimeout(() => this.connect(), delay)
  }

  private handleMessage(message: WebSocketMessage) {
    const handler = this.messageHandlers.get(message.type)
    if (handler) {
      handler(message.payload)
    }
    // Also call wildcard handlers
    const wildcard = this.messageHandlers.get('*')
    if (wildcard) {
      wildcard(message.payload)
    }
  }

  on(messageType: string, handler: (payload: any) => void) {
    this.messageHandlers.set(messageType, handler)
  }

  off(messageType: string) {
    this.messageHandlers.delete(messageType)
  }

  send(message: any) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(message))
    }
  }

  disconnect() {
    if (this.ws) {
      this.ws.close()
      this.ws = null
    }
  }
}

// Singleton instance
export const api = new ApiClient()

// Re-export types
export type { Agent, Task, Metric, SystemStatus, MemoryResult, WebSocketMessage, BridgeControl, TaskCreate, AgentAction, AgentGoal, AgentTool, AgentThought, MessageSend, ToolComplete }
