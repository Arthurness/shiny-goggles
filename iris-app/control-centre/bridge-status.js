// Iris Bridge Status - Displays online/offline status for all bridges
class BridgeStatus {
  constructor(bridgeConfigs, containerElement) {
    this.bridgeConfigs = bridgeConfigs;
    this.container = containerElement;
    this.status = {};
  }

  update(key, online) {
    this.status[key] = online;
    this.render();
  }

  render() {
    if (!this.container) return;
    
    this.container.innerHTML = '';
    for (const [key, bridge] of Object.entries(this.bridgeConfigs)) {
      const online = this.status[key] === true;
      const item = document.createElement('div');
      item.className = 'agent-status-item';
      item.innerHTML = `
        <span class="agent-name">${bridge.name}</span>
        <span class="status-dot ${online ? 'online' : 'offline'}"></span>
        <span class="status-text">${online ? 'Online' : 'Offline'}</span>
      `;
      this.container.appendChild(item);
    }
  }
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = { BridgeStatus };
}
