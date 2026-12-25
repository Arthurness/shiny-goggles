const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('irisAPI', {
  getTasks: () => ipcRenderer.invoke('get-tasks'),
  getConfig: () => ipcRenderer.invoke('get-config'),
  sendTask: (bridgeKey, taskText) => ipcRenderer.invoke('send-task', { bridgeKey, taskText }),
  getBridgeStatus: () => ipcRenderer.invoke('get-bridge-status')
});
