// Pinia store for metrics

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { api, type Metric } from '@/api/client'

export const useMetricsStore = defineStore('metrics', () => {
  const metrics = ref<Record<string, Metric[]>>({})
  const loading = ref<Record<string, boolean>>({})

  async function fetchMetrics(agentId: string, limit = 100) {
    loading.value[agentId] = true
    try {
      const response = await api.getMetrics(agentId, limit)
      metrics.value[agentId] = response.metrics
    } catch (e) {
      console.error(`Failed to fetch metrics for ${agentId}:`, e)
    } finally {
      loading.value[agentId] = false
    }
  }

  function addMetric(agentId: string, metric: Metric) {
    if (!metrics.value[agentId]) {
      metrics.value[agentId] = []
    }
    metrics.value[agentId].push(metric)
    if (metrics.value[agentId].length > 100) {
      metrics.value[agentId] = metrics.value[agentId].slice(-100)
    }
  }

  function getMetrics(agentId: string): Metric[] {
    return metrics.value[agentId] || []
  }

  const latestLatency = computed(() => (agentId: string) => {
    const m = metrics.value[agentId]
    return m && m.length > 0 ? m[m.length - 1].latency_ms : null
  })

  const avgLatency = computed(() => (agentId: string) => {
    const m = metrics.value[agentId]
    if (!m || m.length === 0) return null
    const sum = m.reduce((acc, cur) => acc + cur.latency_ms, 0)
    return Math.round(sum / m.length)
  })

  return {
    metrics,
    loading,
    fetchMetrics,
    addMetric,
    getMetrics,
    latestLatency,
    avgLatency,
  }
})