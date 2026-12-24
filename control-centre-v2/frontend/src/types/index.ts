// Type definitions for Control Centre v2

export interface Agent {
  id: string
  name: string
  port: number
  status: 'healthy' | 'unhealthy' | 'stopped' | 'starting'
  latency_ms: number | null
  capabilities: string[]
  bridge_running: boolean
  last_update: string
  current_goal?: string
  goal_status?: string
  active_tools?: AgentTool[]
  recent_thoughts?: AgentThought[]
  error?: string
}

export interface Task {
  id: string
  agent: string
  prompt: string
  priority: 'low' | 'normal' | 'high' | 'critical'
  context_id: string
  status: 'queued' | 'running' | 'completed' | 'failed'
  created_at: string
  started_at?: string
  completed_at?: string
  result?: string
  error?: string
  is_message?: boolean
}

export interface Metric {
  timestamp: string
  latency_ms: number
  status: string
}

export interface SystemStatus {
  cpu_percent: number
  memory: {
    total: number
    available: number
    percent: number
  }
  disk: {
    total: number
    free: number
    percent: number
  }
  bridges: Record<string, boolean>
  uptime: number
}

export interface MemoryResult {
  scope: string
  file: string
  snippet: string
  line: number
}

export interface WebSocketMessage {
  type: string
  payload: any
}

export type AgentAction = 'start' | 'stop' | 'restart'

export interface BridgeControl {
  action: AgentAction
  agent: string
}

export interface TaskCreate {
  agent: string
  prompt: string
  priority?: 'low' | 'normal' | 'high' | 'critical'
  context_id?: string
}

// ─── New types for goals, tools, thoughts, messaging ──────────────────────

export interface AgentGoal {
  agent_id: string
  goal: string
  status: 'active' | 'completed' | 'paused' | 'none'
  updated_at?: string
  completed_at?: string
}

export interface AgentTool {
  id: string
  agent_id: string
  tool_name: string
  tool_input?: string
  tool_output?: string
  status: 'running' | 'completed' | 'failed'
  started_at: string
  completed_at?: string
}

export interface AgentThought {
  id: string
  agent_id: string
  thought: string
  thought_type: 'reasoning' | 'observation' | 'decision' | 'plan'
  timestamp: string
}

export interface MessageSend {
  agent: string
  message: string
  context_id?: string
}

export interface ToolComplete {
  tool_id: string
  tool_output?: string
  status?: 'completed' | 'failed'
}
