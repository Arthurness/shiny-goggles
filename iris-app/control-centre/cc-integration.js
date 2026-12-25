// ARTHURCORP Iris - Control Centre Integration
// Integrates Iris with the Control Centre (port 4110) for health monitoring
// and agent status tracking.

const CONTROL_CENTRE_URL = 'http://127.0.0.1:4110';

class IrisControlCentre {
  constructor() {
    this.bridgeStatus = {};
    this.pollInterval = null;
  }

  async checkAllBridges(bridgeConfigs) {
    const results = {};
    for (const [key, bridge] of Object.entries(bridgeConfigs)) {
      try {
        const res = await fetch(bridge.url.replace(/\/$/, '') + '/health', {
          signal: AbortSignal.timeout(5000)
        });
        results[key] = res.ok;
      } catch (e) {
        results[key] = false;
      }
    }
    this.bridgeStatus = results;
    return results;
  }

  async startPolling(bridgeConfigs, intervalMs = 30000) {
    await this.checkAllBridges(bridgeConfigs);
    this.pollInterval = setInterval(() => this.checkAllBridges(bridgeConfigs), intervalMs);
  }

  stopPolling() {
    if (this.pollInterval) {
      clearInterval(this.pollInterval);
      this.pollInterval = null;
    }
  }

  getStatus(bridgeKey) {
    return this.bridgeStatus[bridgeKey] ?? false;
  }

  getOnlineBridges() {
    return Object.entries(this.bridgeStatus)
      .filter(([_, online]) => online)
      .map(([key]) => key);
  }

  // Notify Control Centre of task events
  async notifyTaskEvent(eventType, taskData) {
    try {
      await fetch(CONTROL_CENTRE_URL + '/api/messages', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          type: eventType,
          source: 'iris',
          timestamp: new Date().toISOString(),
          data: taskData
        })
      });
    } catch (e) {
      console.warn('Could not notify Control Centre:', e.message);
    }
  }
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = { IrisControlCentre };
}
