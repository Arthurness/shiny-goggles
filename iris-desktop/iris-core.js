// Iris Core - Client-side JavaScript for Electron renderer process
// Iris is her own agent - not Hermes. She controls desktop and Android,
// develops her own skills, modifies her own code, stores her own memories.

class IrisCore {
  constructor() {
    this.skills = [];
    this.memories = [];
    this.temperature = 0.85;
    this.running = false;
  }

  async init() {
    try {
      const config = await window.irisAPI.getConfig();
      this.temperature = config.temperature || 0.85;
      this.name = config.name || 'Iris';
    } catch (e) {
      console.log('Config not loaded yet');
    }
  }

  async executeTask(task, bridgePreference = null) {
    try {
      const result = await window.irisAPI.sendTask(bridgePreference || 'opencode', task);
      return result;
    } catch (e) {
      return { success: false, error: e.message };
    }
  }

  addSkill(name, code, description) {
    return {
      id: 'skill_' + Date.now(),
      name,
      code,
      description,
      created: new Date().toISOString()
    };
  }

  getStatus() {
    return {
      name: this.config?.name || 'Iris',
      temperature: this.temperature,
      running: this.running
    };
  }
}

window.irisCore = new IrisCore();
