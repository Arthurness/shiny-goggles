// Pinia store for system status

import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api, type SystemStatus } from '@/api/client'

export const useSystemStore = defineStore('system', () => {
  const status = ref<SystemStatus | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function fetchStatus() {
    loading.value = true
    error.value = null
    try {
      status.value = await api.getSystemStatus()
    } catch (e) {
      error.value = e instanceof Error ? e.message : 'Failed to fetch system status'
    } finally {
      loading.value = false
    }
  }

  return {
    status,
    loading,
    error,
    fetchStatus,
  }
})