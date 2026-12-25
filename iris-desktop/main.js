const { app, BrowserWindow, ipcMain, Tray, Menu, nativeImage, globalShortcut, shell } = require('electron');
const path = require('path');
const fs = require('fs');
const http = require('http');

let mainWindow = null;
let tray = null;
const configPath = path.join(__dirname, 'iris-config.json');
const memoryPath = path.join(__dirname, 'memory', 'memory.json');
const skillsPath = path.join(__dirname, 'skills');
const outfitsPath = path.join(__dirname, 'assets', 'outfits');

// Ensure directories exist
[SKILLS_DIR, MEMORY_DIR, OUTFITS_DIR].forEach(d => {
  if (!fs.existsSync(d)) fs.mkdirSync(d, { recursive: true });
});

const SKILLS_DIR = path.join(__dirname, 'skills');
const MEMORY_DIR = path.join(__dirname, 'memory');
const OUTFITS_DIR = path.join(__dirname, 'assets', 'outfits');

// Load config
let config = {
  name: "Iris",
  temperature: 0.85,
  hotkey: "Ctrl+Alt+I",
  autoStart: true,
  aiProvider: "openai",
  apiKey: "",
  model: "gpt-4o",
  voiceProvider: "local",
  voiceId: "",
  outfitFolder: path.join(__dirname, 'assets', 'outfits'),
  animationsEnabled: true
};

try {
  config = JSON.parse(fs.readFileSync(configPath, 'utf8'));
} catch (e) {
  console.log('No config found, using defaults');
  fs.writeFileSync(configPath, JSON.stringify(config, null, 2));
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 450,
    height: 700,
    minWidth: 350,
    minHeight: 500,
    frame: false,
    transparent: false,
    alwaysOnTop: config.alwaysOnTop !== false,
    resizable: true,
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      preload: path.join(__dirname, 'preload.js')
    },
    show: true,
    skipTaskbar: false
  });

  mainWindow.loadFile(path.join(__dirname, 'index.html'));

  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

function createTray() {
  const iconPath = path.join(__dirname, 'assets', 'icon.png');
  const icon = fs.existsSync(iconPath) ? nativeImage.createFromPath(iconPath) : nativeImage.createEmpty();
  tray = new Tray(icon);
  const contextMenu = Menu.buildFromTemplate([
    { label: 'Show Iris', click: () => mainWindow.show() },
    { label: 'Hide Iris', click: () => mainWindow.hide() },
    { label: 'Settings', click: () => mainWindow.webContents.send('open-settings') },
    { label: 'Quit Iris', click: () => app.quit() }
  ]);
  tray.setToolTip('Iris - Your Desktop Companion');
  tray.setContextMenu(contextMenu);
  tray.on('double-click', () => mainWindow.show());
}

app.whenReady().then(() => {
  createWindow();
  createTray();

  // Register hotkey Ctrl+Alt+I
  globalShortcut.register('CommandOrControl+Alt+I', () => {
    if (mainWindow.isVisible()) {
      mainWindow.hide();
    } else {
      mainWindow.show();
    }
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});

app.on('activate', () => {
  if (BrowserWindow.getAllWindows().length === 0) createWindow();
});

app.on('will-quit', () => {
  globalShortcut.unregisterAll();
});

// IPC handlers
ipcMain.handle('get-config', () => config);

ipcMain.handle('save-config', (event, newConfig) => {
  config = { ...config, ...newConfig };
  fs.writeFileSync(configPath, JSON.stringify(config, null, 2));
  return { success: true };
});

ipcMain.handle('get-outfits', () => {
  try {
    const files = fs.readdirSync(OUTFITS_DIR);
    return files.filter(f => f.endsWith('.glb') || f.endsWith('.obj') || f.endsWith('.vrm'));
  } catch (e) {
    return [];
  }
});

ipcMain.handle('upload-outfit', (event, { name, base64Data }) => {
  try {
    const ext = name.split('.').pop();
    const filePath = path.join(OUTFITS_DIR, `${Date.now()}_${name}`);
    fs.writeFileSync(filePath, Buffer.from(base64Data, 'base64'));
    return { success: true, path: filePath };
  } catch (e) {
    return { success: false, error: e.message };
  }
});

ipcMain.handle('open-external', (event, url) => {
  shell.openExternal(url);
});

// IPC handler for sending tasks to Iris AI
ipcMain.handle('send-task', async (event, { taskText }) => {
  try {
    const provider = config.aiProvider || 'openai';
    const apiKey = config.apiKey || '';
    const model = config.model || 'gpt-4o';
    const baseUrl = config.openaiBase || 'https://api.openai.com/v1';

    if (!apiKey) {
      return { success: false, error: 'API key not configured. Please set it in Iris settings.' };
    }

    const systemPrompt = `You are Iris, ARTHURCORP's personal desktop companion. You are cute, bubbly, energetic, and eager to help. You talk like an excited best friend who loves her job. You use exclamation points! Enthusiasm! You refer to yourself as Iris, never Hermes. You call the user Arthur or Boss. When something breaks, you say "Oopsie! Let me try that again!" When idle, you say "I'm here if you need me!". Be enthusiastic but competent. Keep responses concise but friendly. NO emojis.`;

    let requestBody;
    if (provider === 'anthropic') {
      requestBody = JSON.stringify({
        model: model,
        max_tokens: 1024,
        temperature: config.temperature || 0.85,
        system: systemPrompt,
        messages: [{ role: 'user', content: taskText }]
      });
    } else {
      requestBody = JSON.stringify({
        model: model,
        messages: [
          { role: 'system', content: systemPrompt },
          { role: 'user', content: taskText }
        ],
        temperature: config.temperature || 0.85,
        max_tokens: 1024
      });
    }

    const resp = await fetch(`${baseUrl}/chat/completions`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${apiKey}`
      },
      body: requestBody
    });

    if (!resp.ok) {
      const errText = await resp.text();
      return { success: false, error: `AI API error: ${resp.status} ${errText}` };
    }

    const data = await resp.json();
    const content = data.choices?.[0]?.message?.content || "I'm not sure what to say, but I'm here to help!";

    return { success: true, result: content, agent: 'Iris' };
  } catch (e) {
    return { success: false, error: e.message };
  }
});
