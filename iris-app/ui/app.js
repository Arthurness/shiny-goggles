// Iris Main Application - Ties together UI, A2A client, and task queue
class IrisApp {
  constructor() {
    this.taskQueue = new IrisTaskQueue();
    this.client = new IrisA2AClient(window.irisAPI ? null : null);
    this.currentGoal = null;
    this.isAnimating = false;
    
    this.bridgeSelect = document.getElementById('bridge-select');
    this.taskInput = document.getElementById('task-input');
    this.sendBtn = document.getElementById('send-btn');
    this.chatMessages = document.getElementById('chat-messages');
    this.taskList = document.getElementById('task-list');
    this.goalText = document.getElementById('goal-text');
    this.irisStatus = document.getElementById('iris-status');
    this.irisAvatar = document.getElementById('iris-avatar');
    this.bridgeIndicator = document.getElementById('bridge-indicator');
    
    this.init();
  }

  async init() {
    // Load config and templates
    const config = await window.irisAPI.getConfig();
    this.populateBridgeSelect(config.bridges);
    
    // Load existing tasks
    await this.taskQueue.load();
    this.renderTasks();
    
    // Load bridge health
    await this.refreshBridgeStatus();
    
    // Set up interval for health checks
    setInterval(() => this.refreshBridgeStatus(), 30000);
    
    // Set up event listeners
    this.sendBtn.addEventListener('click', () => this.handleSend());
    this.taskInput.addEventListener('keypress', (e) => {
      if (e.key === 'Enter') this.handleSend();
    });
    
    // Set idle animation
    this.setIdleAnimation();
  }

  populateBridgeSelect(bridges) {
    this.bridgeSelect.innerHTML = '<option value="">-- Select Bridge --</option>';
    for (const [key, bridge] of Object.entries(bridges)) {
      const option = document.createElement('option');
      option.value = key;
      option.textContent = `${bridge.name} (${bridge.role})`;
      this.bridgeSelect.appendChild(option);
    }
  }

  async handleSend() {
    const bridgeKey = this.bridgeSelect.value;
    const taskText = this.taskInput.value.trim();
    
    if (!bridgeKey) {
      this.showIrisMessage("Please pick a bridge first! 🙈");
      return;
    }
    
    if (!taskText) {
      this.showIrisMessage("You need to tell me what to do first! ✍️");
      return;
    }
    
    this.taskInput.value = '';
    this.showUserMessage(taskText);
    
    // Show Iris thinking
    this.setAvatarAnimation('task-spin');
    this.setIrisStatus("Working...");
    this.showIrisMessage("Sending to " + this.bridgeSelect.options[this.bridgeSelect.selectedIndex].text.split(' ')[0] + "... ⏳");
    
    try {
      const result = await this.taskQueue.addTask(bridgeKey, taskText);
      
      if (result.success) {
        this.showIrisMessage("Task complete! Here's what " + result.agent + " came back with: 🎉\n\n" + result.result);
        this.setCurrentGoal(result.prompt || taskText, 'completed');
      } else {
        this.showIrisMessage("Oopsie! " + (result.error || 'Something went wrong') + " Let me try again! 🔄");
        this.setCurrentGoal(taskText, 'failed');
      }
    } catch (e) {
      this.showIrisMessage("Oopsie! " + e.message + " Let me try that again! 🔄");
      this.setCurrentGoal(taskText, 'failed');
    }
    
    this.setAvatarAnimation('idle-bounce');
    this.setIrisStatus("Idle");
    this.renderTasks();
  }

  showUserMessage(text) {
    const div = document.createElement('div');
    div.className = 'message user-message';
    div.innerHTML = '<div class="message-bubble">' + this.escapeHtml(text) + '</div>';
    this.chatMessages.appendChild(div);
    this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
  }

  showIrisMessage(text) {
    const div = document.createElement('div');
    div.className = 'message iris-message';
    div.innerHTML = '<div class="message-avatar">I</div><div class="message-bubble iris-bubble">' + this.escapeHtml(text) + '</div>';
    this.chatMessages.appendChild(div);
    this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
  }

  escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }

  async refreshBridgeStatus() {
    try {
      const status = await window.irisAPI.getBridgeStatus();
      const indicators = [];
      for (const [key, online] of Object.entries(status)) {
        indicators.push(key + ': ' + (online ? '🟢' : '🔴'));
      }
      this.bridgeIndicator.textContent = indicators.join('  ');
    } catch (e) {
      this.bridgeIndicator.textContent = 'Unable to check bridge status';
    }
  }

  setCurrentGoal(text, status) {
    this.goalText.textContent = text;
    this.goalText.className = 'goal-' + status;
  }

  setAvatarAnimation(animation) {
    this.irisAvatar.className = 'iris-avatar';
    if (animation) {
      this.irisAvatar.classList.add(animation);
    }
  }

  setIdleAnimation() {
    this.irisAvatar.classList.add('idle-bounce');
    this.irisAvatar.classList.add('wink');
  }

  setAvatarAnimation(animation) {
    this.irisAvatar.className = 'iris-avatar';
    if (animation === 'idle-bounce') {
      this.irisAvatar.classList.add('idle-bounce', 'wink');
    } else if (animation === 'task-spin') {
      this.irisAvatar.classList.add('task-spin');
    } else if (animation === 'celebrate') {
      this.irisAvatar.classList.add('celebrate');
    }
  }

  setIrisStatus(text) {
    this.irisStatus.textContent = text;
  }

  renderTasks() {
    const tasks = this.taskQueue.getTasks();
    this.taskList.innerHTML = '';
    
    if (tasks.length === 0) {
      this.taskList.innerHTML = '<div style="text-align:center; color:#94a3b8; font-size:13px; padding:20px;">No tasks yet. Send Iris your first task!</div>';
      return;
    }
    
    // Show most recent first
    [...tasks].reverse().forEach(task => {
      const div = document.createElement('div');
      div.className = 'task-item';
      div.innerHTML = `
        <div class="task-info">
          <div class="task-title">${this.escapeHtml(task.prompt)}</div>
          <div class="task-meta">
            <span>${task.agent}</span>
            <span>${new Date(task.created).toLocaleTimeString()}</span>
          </div>
        </div>
        <span class="status-badge status-${task.status}">${task.status}</span>
      `;
      this.taskList.appendChild(div);
    });
  }
}

// Initialize Iris app when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
  window.irisApp = new IrisApp();
});
