// Iris Task Queue - Client-side task management
class IrisTaskQueue {
  constructor() {
    this.tasks = [];
  }

  async load() {
    if (window.irisAPI && window.irisAPI.getTasks) {
      this.tasks = await window.irisAPI.getTasks();
    }
    return this.tasks;
  }

  async addTask(bridgeKey, taskText) {
    if (window.irisAPI && window.irisAPI.sendTask) {
      const result = await window.irisAPI.sendTask(bridgeKey, taskText);
      const task = {
        id: result.taskId || 'iris-' + Date.now(),
        agent: bridgeKey,
        prompt: taskText,
        priority: 'normal',
        status: result.success ? 'running' : 'failed',
        result: result.result,
        error: result.error,
        created: new Date().toISOString(),
        completed: result.success ? new Date().toISOString() : null
      };
      this.tasks.push(task);
      return task;
    }
    throw new Error('irisAPI not available');
  }

  getTasks() {
    return this.tasks;
  }

  getTaskById(id) {
    return this.tasks.find(t => t.id === id);
  }

  getTasksByStatus(status) {
    return this.tasks.filter(t => t.status === status);
  }
}
