const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('irisAPI', {
  getConfig: () => ipcRenderer.invoke('get-config'),
  saveConfig: (config) => ipcRenderer.invoke('save-config', config),
  getOutfits: () => ipcRenderer.invoke('get-outfits'),
  uploadOutfit: (name, base64Data) => ipcRenderer.invoke('upload-outfit', { name, base64Data }),
  openExternal: (url) => ipcRenderer.invoke('open-external', url),
  sendTask: (taskText) => ipcRenderer.invoke('send-task', { taskText })
});
