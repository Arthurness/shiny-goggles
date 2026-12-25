// Iris Health Monitor - Monitors all A2A bridges
// Polls /health endpoints and tracks online/offline status

class HealthMonitor {
  constructor(bridgeConfigs, intervalMs = 30000) {
    this.bridgeConfigs = bridgeConfigs;
    this.intervalMs = intervalMs;
    this.status = {};
    this.timer = null;
    this.onStatusChange = null; // callback: (key, online) => void
  }

  async checkSingle(bridgeKey, bridgeConfig) {
    try {
      const res = await fetch(bridgeConfig.url.replace(/\/$/, '') + '/health', {
        signal: AbortSignal.timeout(bridgeConfig.health?.timeout_ms || 5000)
      });
      const online = res.ok;
      const wasOnline = this.status[bridgeKey];
      this.status[bridgeKey] = online;
      if (wasOnline !== undefined && wasOnline !== online && this.onStatusChange) {
        this.onStatusChange(bridgeKey, online);
      }
      return online;
    } catch (e) {
      this.status[bridgeKey] = false;
      if (this.status[bridgeKey] !== undefined && this.onStatusChange) {
        this.onStatusChange(bridgeKey, false);
      }
      return false;
    }
  }

  async checkAll() {
    const results = {};
    for (const [key, bridge] of Object.entries(this.bridgeConfigs)) {
      results[key] = await this.checkSingle(key, bridge);
    }
    return results;
  }

  start() {
    this.checkAll();
    this.timer = setInterval(() => this.checkAll(), this.intervalMs);
  }

  stop() {
    if (this.timer) {
      clearInterval(this.timer);
      this.timer = null;
    }
  }

  isOnline(bridgeKey) {
    return this.status[bridgeKey] === true;
  }

  getOnlineCount() {
    return Object.values(this.status).filter(Boolean).length;
  }

  getTotalCount() {
    return Object.keys(this.bridgeConfigs).length;
  }
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = { HealthMonitor };
}
