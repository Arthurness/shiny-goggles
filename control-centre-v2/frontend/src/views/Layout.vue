<script setup lang="ts">
import { useRouter, useRoute } from 'vue-router'
import { onMounted } from 'vue'
import { useWsStore } from '@/stores/websocket'
import { useAgentStore } from '@/stores/agents'
import { useTaskStore } from '@/stores/tasks'
import { useSystemStore } from '@/stores/system'

const router = useRouter()
const route = useRoute()
const wsStore = useWsStore()
const agentStore = useAgentStore()
const taskStore = useTaskStore()
const systemStore = useSystemStore()

const sidebarOpen = ref(false)

const navItems = [
  { path: '/', label: 'Dashboard', icon: 'M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6' },
  { path: '/agents', label: 'Agents', icon: 'M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10' },
  { path: '/messaging', label: 'Messaging', icon: 'M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7zM12 12c-4.714 0-7 4.286-7 7s2.286 7 7 7 7-4.286 7-7-2.286-7-7-7z' },
  { path: '/tasks', label: 'Tasks', icon: 'M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4' },
  { path: '/memory', label: 'Memory', icon: 'M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z' },
  { path: '/system', label: 'System', icon: 'M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z M15 12a3 3 0 11-6 0 3 3 0 016 0z' },
]

onMounted(async () => {
  await wsStore.connect()
  await Promise.all([
    agentStore.fetchAgents(),
    taskStore.fetchTasks(),
    systemStore.fetchStatus(),
  ])
  
  // Periodic refresh
  setInterval(() => {
    agentStore.fetchAgents()
    systemStore.fetchStatus()
  }, 30000)
})

function toggleSidebar() {
  sidebarOpen.value = !sidebarOpen.value
}

function closeSidebar() {
  sidebarOpen.value = false
}
</script>

<template>
  <div class="min-h-screen bg-dark-bg flex">
    <!-- Mobile sidebar overlay -->
    <div 
      v-if="sidebarOpen" 
      class="fixed inset-0 z-40 bg-black/50 lg:hidden"
      @click="closeSidebar"
      aria-hidden="true"
    ></div>

    <!-- Sidebar -->
    <aside 
      :class="[
        'fixed lg:static inset-y-0 left-0 z-50 w-64 bg-dark-card border-r border-dark-border transform transition-transform duration-300',
        sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
      ]"
      class="flex flex-col"
    >
      <div class="flex items-center justify-between h-16 px-4 border-b border-dark-border">
        <h1 class="text-xl font-bold text-primary-400 flex items-center gap-2">
          <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 20l4-16m4 4l4 4-4 4M6 16l-4-4 4-4" />
          </svg>
          ARTHURCORP
        </h1>
        <button 
          @click="closeSidebar" 
          class="lg:hidden p-2 rounded-lg hover:bg-dark-border text-dark-muted"
          aria-label="Close sidebar"
        >
          <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      <nav class="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        <router-link
          v-for="item in navItems"
          :key="item.path"
          :to="item.path"
          class="flex items-center gap-3 px-3 py-2.5 rounded-lg text-dark-muted hover:text-dark-text hover:bg-dark-border transition-colors"
          @click="closeSidebar"
        >
          <svg class="w-5 h-5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path :d="item.icon" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" />
          </svg>
          {{ item.label }}
        </router-link>
      </nav>

      <div class="p-4 border-t border-dark-border">
        <div class="flex items-center gap-3">
          <div class="w-2 h-2 rounded-full bg-green-400 animate-pulse" v-if="wsStore.connected"></div>
          <div class="w-2 h-2 rounded-full bg-yellow-400 animate-pulse" v-else-if="wsStore.connecting"></div>
          <div class="w-2 h-2 rounded-full bg-red-400" v-else></div>
          <span class="text-sm text-dark-muted">
            {{ wsStore.connected ? 'Connected' : wsStore.connecting ? 'Connecting...' : 'Disconnected' }}
          </span>
        </div>
      </div>
    </aside>

    <!-- Main content -->
    <main class="flex-1 lg:ml-0 min-w-0 flex flex-col">
      <!-- Top bar -->
      <header class="h-16 bg-dark-card border-b border-dark-border flex items-center justify-between px-6 sticky top-0 z-30">
        <button 
          @click="toggleSidebar" 
          class="lg:hidden p-2 rounded-lg hover:bg-dark-border text-dark-text"
          aria-label="Open sidebar"
        >
          <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16" />
          </svg>
        </button>

        <h2 class="text-lg font-semibold text-dark-text capitalize">
          {{ route.meta.title || 'Dashboard' }}
        </h2>

        <div class="flex items-center gap-4">
          <span class="text-sm text-dark-muted hidden sm:block">
            {{ new Date().toLocaleTimeString() }}
          </span>
        </div>
      </header>

      <!-- Page content -->
      <div class="flex-1 p-6 overflow-auto">
        <router-view @click="closeSidebar" />
      </div>
    </main>
  </div>
</template>