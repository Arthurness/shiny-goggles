// Iris A2A Client - Communicates with ARTHURCORP bridge fleet
// Works both in Electron (via IPC) and standalone (via fetch)

class IrisA2AClient {
  constructor(config) {
    this.config = config;
  }

  async sendTask(bridgeKey, taskText, taskId = null) {
    const bridge = this.config.bridges[bridgeKey];
    if (!bridge) {
      return { success: false, error: `Unknown bridge: ${bridgeKey}` };
    }

    const id = taskId || 'iris-' + Math.random().toString(36).substr(2, 8);

    const payload = {
      task: taskText,
      context: {
        task_id: id,
        session_id: 'iris',
        agent_id: 'iris',
        source: 'iris'
      }
    };

    try {
      // Try Electron IPC first (if available)
      if (window.irisAPI && window.irisAPI.sendTask) {
        return await window.irisAPI.sendTask(bridgeKey, taskText);
      }

      // Fallback to fetch
      const response = await fetch(bridge.url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
        signal: AbortSignal.timeout(60000)
      });
      return await response.json();
    } catch (e) {
      return { success: false, error: e.message };
    }
  }

  async getBridgeStatus() {
    const results = {};
    for (const [key, bridge] of Object.entries(this.config.bridges)) {
      try {
        const res = await fetch(bridge.url.replace(/\/$/, '') + '/health', {
          signal: AbortSignal.timeout(5000)
        });
        results[key] = res.ok;
      } catch (e) {
        results[key] = false;
      }
    }
    return results;
  }
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = { IrisA2AClient };
}
