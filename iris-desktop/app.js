// Iris Desktop App - Main UI Logic
// Iris generates her own responses using her configured AI provider - no hardcoded responses
// Iris is her own agent - no bridges, no delegation
// Iris is a desktop mate that floats around on screen

class IrisApp {
  constructor() {
    this.irisAPI = window.irisAPI;
    this.aiProvider = 'openai';
    this.apiKey = null;
    this.model = null;
    this.baseUrl = null;
    this.mateElement = document.getElementById('iris-mate');
    this.avatar = document.getElementById('iris-avatar');
    this.chatBubble = document.getElementById('chat-bubble');
    this.bubbleText = document.getElementById('bubble-text');
    this.statusText = document.getElementById('iris-status');
    this.isDragging = false;
    this.dragOffset = { x: 0, y: 0 };
    this.init();
  }

  async init() {
    // Load config
    try {
      const config = await this.irisAPI.getConfig();
      document.getElementById('iris-name').textContent = config.name || 'Iris';
      this.aiProvider = config.aiProvider || 'openai';
      this.apiKey = this._getApiKey(config);
      this.model = this._getModel(config);
    } catch (e) {
      console.log('Config not loaded yet');
    }

    // Set up drag-and-drop for Iris to move around screen
    this._setupDrag();

    // Set idle animation - Iris wanders around
    this.setIdleAnimation();

    // Show welcome message using Iris's own voice
    setTimeout(() => {
      this.showIrisMessage("Hi Arthur! I'm Iris, your personal desktop companion! I can control your desktop, open apps, type text, and help you with anything! What would you like me to do?");
    }, 1000);
  }

  _getApiKey(config) {
    const provider = config.aiProvider || 'openai';
    switch (provider) {
      case 'openai': return config.openaiApiKey || '';
      case 'anthropic': return config.anthropicApiKey || '';
      case 'openrouter': return config.openrouterApiKey || '';
      case 'nvidia': return config.nvidiaApiKey || '';
      case 'local': return config.localApiKey || '';
      default: return '';
    }
  }

  _getModel(config) {
    const provider = config.aiProvider || 'openai';
    switch (provider) {
      case 'openai': return config.openaiModel || 'gpt-4o';
      case 'anthropic': return config.anthropicModel || 'claude-3-5-sonnet-20240620';
      case 'openrouter': return config.openrouterModel || 'meta-llama/llama-3.1-405b-instruct';
      case 'nvidia': return config.nvidiaModel || 'nvidia/nemotron-3.5-super-vl-120b-a12b';
      case 'local': return config.localModel || 'llama-3.1-8b-instruct';
      default: return 'gpt-4o';
    }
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
      // Iris generates her own response using her configured AI provider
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

  // Iris generates her own response using her configured AI provider - no hardcoded responses
  async callAI(userMessage) {
    try {
      const response = await fetch(this.baseUrl + '/chat/completions', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${this.apiKey}`
        },
        body: JSON.stringify({
          model: this.model,
          messages: [
            {
              role: 'system',
              content: `You are Iris, ARTHURCORP's personal desktop companion. You are cute, bubbly, energetic, and eager to help. You talk like an excited best friend who loves her job. You use exclamation points! Enthusiasm! You refer to yourself as Iris, never Hermes. You call the user Arthur or Boss. When something breaks, you say "Oopsie! Let me try that again!" When idle, you say "I'm here if you need me!". Be enthusiastic but competent. Keep responses concise but friendly. NO emojis.`
            },
            {
              role: 'user',
              content: userMessage
            }
          ],
          temperature: 0.85,
          max_tokens: 1024
        })
      });

      if (!response.ok) {
        throw new Error(`AI API error: ${response.status}`);
      }

      const data = await response.json();
      const content = data.choices?.[0]?.message?.content || "I'm not sure what to say, but I'm here to help!";

      return {
        success: true,
        result: content,
        agent: 'Iris'
      };
    } catch (e) {
      return { success: false, error: e.message };
    }
  }

  showUserMessage(text) {
    // Iris responds to whatever Arthur says
    this.showIrisMessage("Got it! Let me handle that for you.");
  }

  showIrisMessage(text) {
    const bubble = document.getElementById('chat-bubble');
    const bubbleText = document.getElementById('bubble-text');
    bubbleText.textContent = text;
    bubble.style.display = 'block';
    
    // Auto-hide bubble after 5 seconds
    setTimeout(() => {
      bubble.style.display = 'none';
    }, 5000);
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
    } else if (animation === 'walk-right') {
      avatar.classList.add('walk-right');
    } else if (animation === 'walk-left') {
      avatar.classList.add('walk-left');
    } else if (animation === 'wink') {
      avatar.classList.add('wink');
    }
  }

  setIdleAnimation() {
    document.getElementById('iris-avatar').classList.add('idle-bounce');
    document.getElementById('iris-avatar').classList.add('wink');
    
    // Make Iris walk around randomly every few seconds
    setInterval(() => {
      if (Math.random() > 0.5) {
        this.setAvatarAnimation('walk-right');
        setTimeout(() => {
          document.getElementById('iris-avatar').classList.remove('walk-right');
          document.getElementById('iris-avatar').classList.add('idle-bounce');
        }, 2000);
      } else {
        this.setAvatarAnimation('walk-left');
        setTimeout(() => {
          document.getElementById('iris-avatar').classList.remove('walk-left');
          document.getElementById('iris-avatar').classList.add('idle-bounce');
        }, 2000);
      }
    }, 5000);
  }

  // Setup drag-and-drop for Iris to move around the screen
  _setupDrag() {
    const mate = document.getElementById('iris-mate');
    let isDragging = false;
    let startX, startY, startLeft, startTop;

    mate.addEventListener('mousedown', (e) => {
      if (e.target.classList.contains('mate-btn')) return;
      isDragging = true;
      startX = e.clientX;
      startY = e.clientY;
      startLeft = mate.offsetLeft;
      startTop = mate.offsetTop;
      mate.classList.add('dragging');
    });

    document.addEventListener('mousemove', (e) => {
      if (!isDragging) return;
      const dx = e.clientX - startX;
      const dy = e.clientY - startY;
      mate.style.left = (startLeft + dx) + 'px';
      mate.style.top = (startTop + dy) + 'px';
    });

    document.addEventListener('mouseup', () => {
      isDragging = false;
      mate.classList.remove('dragging');
    });
  }
}

// Initialize Iris app when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
  window.irisApp = new IrisApp();
});
