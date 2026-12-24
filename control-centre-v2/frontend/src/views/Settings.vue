<script setup lang="ts">
import { ref } from 'vue'

const settings = ref({
  theme: 'dark',
  autoRefresh: true,
  refreshInterval: 30,
  wsReconnect: true,
  maxTasks: 100,
  logLevel: 'info',
})

const saveSettings = () => {
  localStorage.setItem('control-centre-settings', JSON.stringify(settings.value))
  alert('Settings saved!')
}

const resetSettings = () => {
  settings.value = {
    theme: 'dark',
    autoRefresh: true,
    refreshInterval: 30,
    wsReconnect: true,
    maxTasks: 100,
    logLevel: 'info',
  }
  localStorage.removeItem('control-centre-settings')
}

onMounted(() => {
  const saved = localStorage.getItem('control-centre-settings')
  if (saved) {
    try {
      settings.value = { ...settings.value, ...JSON.parse(saved) }
    } catch (e) {
      console.error('Failed to parse settings:', e)
    }
  }
})

watch(settings, (newVal) => {
  localStorage.setItem('control-centre-settings', JSON.stringify(newVal))
}, { deep: true })

import { watch, onMounted } from 'vue'
</script>

<template>
  <div class="space-y-6 max-w-2xl">
    <h1 class="text-2xl font-bold">Settings</h1>

    <!-- Appearance -->
    <div class="card space-y-6">
      <h2 class="text-lg font-semibold">Appearance</h2>
      <div class="space-y-4">
        <div>
          <label class="block text-sm text-dark-muted mb-2">Theme</label>
          <div class="flex gap-4">
            <label class="flex items-center gap-2 cursor-pointer">
              <input type="radio" v-model="settings.theme" value="dark" class="accent-primary-500" />
              <span>Dark</span>
            </label>
            <label class="flex items-center gap-2 cursor-pointer">
              <input type="radio" v-model="settings.theme" value="light" class="accent-primary-500" />
              <span>Light</span>
            </label>
            <label class="flex items-center gap-2 cursor-pointer">
              <input type="radio" v-model="settings.theme" value="system" class="accent-primary-500" />
              <span>System</span>
            </label>
          </div>
        </div>
      </div>
    </div>

    <!-- Behavior -->
    <div class="card space-y-6">
      <h2 class="text-lg font-semibold">Behavior</h2>
      <div class="space-y-4">
        <div class="flex items-center justify-between">
          <div>
            <p class="font-medium">Auto Refresh</p>
            <p class="text-sm text-dark-muted">Automatically refresh agent status and system metrics</p>
          </div>
          <label class="relative inline-flex items-center cursor-pointer">
            <input type="checkbox" v-model="settings.autoRefresh" class="sr-only peer" />
            <div class="w-11 h-6 bg-dark-border peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-primary-500/30 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-primary-600"></div>
          </label>
        </div>

        <div>
          <label class="block text-sm text-dark-muted mb-2">Refresh Interval (seconds)</label>
          <input type="number" v-model.number="settings.refreshInterval" min="5" max="300" step="5" class="input max-w-xs" />
        </div>

        <div class="flex items-center justify-between">
          <div>
            <p class="font-medium">WebSocket Auto-Reconnect</p>
            <p class="text-sm text-dark-muted">Automatically reconnect if connection is lost</p>
          </div>
          <label class="relative inline-flex items-center cursor-pointer">
            <input type="checkbox" v-model="settings.wsReconnect" class="sr-only peer" />
            <div class="w-11 h-6 bg-dark-border peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-primary-500/30 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-primary-600"></div>
          </label>
        </div>

        <div>
          <label class="block text-sm text-dark-muted mb-2">Max Tasks to Display</label>
          <input type="number" v-model.number="settings.maxTasks" min="10" max="500" step="10" class="input max-w-xs" />
        </div>

        <div>
          <label class="block text-sm text-dark-muted mb-2">Log Level</label>
          <select v-model="settings.logLevel" class="input max-w-xs">
            <option value="debug">Debug</option>
            <option value="info">Info</option>
            <option value="warn">Warning</option>
            <option value="error">Error</option>
          </select>
        </div>
      </div>
    </div>

    <!-- Data Management -->
    <div class="card space-y-6">
      <h2 class="text-lg font-semibold">Data Management</h2>
      <div class="space-y-4">
        <button @click="exportData" class="btn btn-secondary">
          <svg class="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" /></svg>
          Export Settings
        </button>
        <button @click="importData" class="btn btn-secondary">
          <svg class="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75v-2.25M3 16.5v-2.25A2.25 2.25 0 015.25 12h13.5A2.25 2.25 0 0121 14.25v2.25" /></svg>
          Import Settings
        </button>
        <input type="file" ref="fileInput" accept=".json" class="hidden" @change="handleFileImport" />
      </div>
    </div>

    <!-- Danger Zone -->
    <div class="card border-red-500/30 space-y-6">
      <h2 class="text-lg font-semibold text-red-400">Danger Zone</h2>
      <div class="space-y-4">
        <button @click="resetSettings" class="btn btn-danger">
          <svg class="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" /></svg>
          Reset All Settings
        </button>
        <p class="text-sm text-dark-muted">This will restore all settings to their defaults.</p>
      </div>
    </div>
  </div>
</template>