// Pinia store for tasks

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { api, type Task, type TaskCreate } from '@/api/client'

export const useTaskStore = defineStore('tasks', () => {
  const tasks = ref<Task[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)
  const selectedTask = ref<Task | null>(null)

  const tasksByStatus = computed(() => {
    const grouped: Record<string, Task[]> = {
      queued: [],
      running: [],
      completed: [],
      failed: [],
    }
    for (const task of tasks.value) {
      grouped[task.status]?.push(task)
    }
    return grouped
  })

  const recentTasks = computed(() => [...tasks.value].sort((a, b) => 
    new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
  ).slice(0, 50))

  async function fetchTasks(limit = 50, status?: string) {
    loading.value = true
    error.value = null
    try {
      const response = await api.getTasks(limit, status)
      tasks.value = response.tasks
    } catch (e) {
      error.value = e instanceof Error ? e.message : 'Failed to fetch tasks'
    } finally {
      loading.value = false
    }
  }

  async function createTask(task: TaskCreate) {
    try {
      const newTask = await api.createTask(task)
      tasks.value.unshift(newTask)
      return newTask
    } catch (e) {
      error.value = e instanceof Error ? e.message : 'Failed to create task'
      throw e
    }
  }

  function updateTask(updatedTask: Task) {
    const index = tasks.value.findIndex(t => t.id === updatedTask.id)
    if (index !== -1) {
      tasks.value[index] = updatedTask
    }
    if (selectedTask.value?.id === updatedTask.id) {
      selectedTask.value = updatedTask
    }
  }

  function selectTask(task: Task | null) {
    selectedTask.value = task
  }

  function clearError() {
    error.value = null
  }

  return {
    tasks,
    loading,
    error,
    selectedTask,
    tasksByStatus,
    recentTasks,
    fetchTasks,
    createTask,
    updateTask,
    selectTask,
    clearError,
  }
})