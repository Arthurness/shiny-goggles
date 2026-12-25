// Iris Desktop App - Main UI Logic
// Iris generates her own responses using her configured AI provider - no hardcoded responses
// Iris is her own agent - no bridges, no delegation
class IrisApp {
  constructor() {
    this.irisAPI = window.irisAPI;
    this.init();
  }

  async init() {
    // Load config
    try {
      const config = await this.irisAPI.getConfig();
      document.getElementById('iris-name').textContent = config.name || 'Iris';
    } catch (e) {
      console.log('Config not loaded yet');
    }

    // Set up event listeners
    document.getElementById('send-btn').addEventListener('click', () => this.handleSend());
    document.getElementById('task-input').addEventListener('keypress', (e) => {
      if (e.key === 'Enter') this.handleSend();
    });

    // Hide window button
    document.getElementById('close-btn').addEventListener('click', () => {
      document.getElementById('iris-window').style.display = 'none';
    });

    // Minimize button
    document.getElementById('min-btn').addEventListener('click', () => {
      document.getElementById('iris-window').style.display = 'none';
    });

    // Set idle animation
    this.setIdleAnimation();

    // Show welcome message using Iris's own voice
    setTimeout(() => {
      this.showIrisMessage("Hi Arthur! I'm Iris, your personal desktop companion! I can control your desktop, open apps, type text, and help you with anything! What would you like me to do?");
    }, 1000);
  }

  async handleSend() {
    const taskInput = document.getElementById('task-input');
    const taskText = taskInput.value.trim();

    if (!taskText) {
      this.showIrisMessage("Tell me what to do first!");
      return;
    }

    taskInput.value = '';
    this.showUserMessage(taskText);

    // Iris thinking state
    this.setAvatarAnimation('task-spin');
    this.showIrisMessage("Working on it...");

    try {
      // Iris generates her own response using her configured AI provider - no hardcoded responses
      const result = await this.irisAPI.sendTask(taskText);

      if (result.success) {
        this.showIrisMessage(result.result);
      } else {
        this.showIrisMessage(`Oopsie! ${result.error || 'Something went wrong'} Let me try again!`);
      }
    } catch (e) {
      this.showIrisMessage(`Oopsie! ${e.message} Let me try that again!`);
    }

    this.setAvatarAnimation('idle-bounce');
  }

  showUserMessage(text) {
    const div = document.createElement('div');
    div.className = 'message user-message';
    div.innerHTML = '<div class="message-bubble">' + this.escapeHtml(text) + '</div>';
    document.getElementById('chat-messages').appendChild(div);
    document.getElementById('chat-messages').scrollTop = document.getElementById('chat-messages').scrollHeight;
  }

  showIrisMessage(text) {
    const div = document.createElement('div');
    div.className = 'message iris-message';
    div.innerHTML = '<div class="message-avatar">I</div><div class="message-bubble iris-bubble">' + this.escapeHtml(text) + '</div>';
    document.getElementById('chat-messages').appendChild(div);
    document.getElementById('chat-messages').scrollTop = document.getElementById('chat-messages').scrollHeight;
  }

  escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }

  setAvatarAnimation(animation) {
    const avatar = document.getElementById('iris-avatar');
    avatar.className = 'iris-avatar';
    if (animation === 'idle-bounce') {
      avatar.classList.add('idle-bounce');
    } else if (animation === 'task-spin') {
      avatar.classList.add('task-spin');
    } else if (animation === 'celebrate') {
      avatar.classList.add('celebrate');
    }
  }

  setIdleAnimation() {
    document.getElementById('iris-avatar').classList.add('idle-bounce');
  }
}

// Initialize Iris app when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
  window.irisApp = new IrisApp();
});
