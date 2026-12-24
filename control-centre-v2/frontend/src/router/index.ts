// Vue Router configuration

import { createRouter, createWebHistory } from 'vue-router'
import Layout from '@/views/Layout.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      component: Layout,
      children: [
        {
          path: '',
          name: 'dashboard',
          component: () => import('@/views/Dashboard.vue'),
          meta: { title: 'Dashboard' },
        },
        {
          path: 'agents',
          name: 'agents',
          component: () => import('@/views/Agents.vue'),
          meta: { title: 'Agents' },
        },
        {
          path: 'agents/:id',
          name: 'agent-detail',
          component: () => import('@/views/AgentDetail.vue'),
          meta: { title: 'Agent Detail' },
          props: true,
        },
        {
          path: 'messaging',
          name: 'messaging',
          component: () => import('@/views/Messaging.vue'),
          meta: { title: 'Messaging' },
        },
        {
          path: 'tasks',
          name: 'tasks',
          component: () => import('@/views/Tasks.vue'),
          meta: { title: 'Tasks' },
        },
        {
          path: 'tasks/:id',
          name: 'task-detail',
          component: () => import('@/views/TaskDetail.vue'),
          meta: { title: 'Task Detail' },
          props: true,
        },
        {
          path: 'memory',
          name: 'memory',
          component: () => import('@/views/Memory.vue'),
          meta: { title: 'Memory' },
        },
        {
          path: 'system',
          name: 'system',
          component: () => import('@/views/System.vue'),
          meta: { title: 'System' },
        },
        {
          path: 'settings',
          name: 'settings',
          component: () => import('@/views/Settings.vue'),
          meta: { title: 'Settings' },
        },
      ],
    },
    {
      path: '/:pathMatch(.*)*',
      redirect: '/',
    },
  ],
})

export default router
