const { app, BrowserWindow, ipcMain, Tray, Menu, nativeImage } = require('electron');
const path = require('path');
const fs = require('fs');
const http = require('http');

let mainWindow = null;
let tray = null;
const configPath = path.join(__dirname, 'iris-config.json');
const tasksPath = path.join(__dirname, 'tasks.json');

// Load config
let config = {};
try {
  config = JSON.parse(fs.readFileSync(configPath, 'utf8'));
} catch (e) {
  console.warn('Could not load iris-config.json:', e.message);
}

// Load tasks
let tasks = [];
try {
  tasks = JSON.parse(fs.readFileSync(tasksPath, 'utf8'));
} catch (e) {
  console.log('No existing tasks file, starting fresh');
}

function saveTasks() {
  fs.writeFileSync(tasksPath, JSON.stringify(tasks, null, 2));
}

function generateTaskId() {
  return 'iris-' + Math.random().toString(36).substr(2, 8);
}

function sendTaskToBridge(bridgeUrl, taskText, taskId) {
  return new Promise((resolve, reject) => {
    const payload = JSON.stringify({
      task: taskText,
      context: {
        task_id: taskId,
        session_id: 'iris',
        agent_id: 'iris',
        source: 'iris'
      }
    });

    const url = new URL(bridgeUrl);
    const options = {
      hostname: url.hostname,
      port: url.port,
      path: url.pathname || '/',
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Content-Length': Buffer.byteLength(payload)
      },
      timeout: 60000
    };

    const req = http.request(options, (res) => {
      let data = '';
      res.on('data', chunk => data += chunk);
      res.on('end', () => {
        try {
          const parsed = JSON.parse(data);
          resolve(parsed);
        } catch (e) {
          resolve({ success: false, error: 'Invalid response from bridge' });
        }
      });
    });

    req.on('error', (e) => {
      resolve({ success: false, error: e.message });
    });

    req.on('timeout', () => {
      req.destroy();
      resolve({ success: false, error: 'Request timed out' });
    });

    req.write(payload);
    req.end();
  });
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 400,
    height: 650,
    minWidth: 350,
    minHeight: 550,
    frame: false,
    transparent: false,
    alwaysOnTop: false,
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      preload: path.join(__dirname, 'preload.js')
    },
    show: true
  });

  mainWindow.loadFile(path.join(__dirname, 'index.html'));

  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

function createTray() {
  const icon = nativeImage.createFromPath(path.join(__dirname, 'assets', 'icon.png'));
  tray = new Tray(icon);
  const contextMenu = Menu.buildFromTemplate([
    { label: 'Show Iris', click: () => mainWindow.show() },
    { label: 'Hide Iris', click: () => mainWindow.hide() },
    { label: 'Quit', click: () => app.quit() }
  ]);
  tray.setToolTip('Iris - ARTHURCORP');
  tray.setContextMenu(contextMenu);
  tray.on('double-click', () => mainWindow.show());
}

app.whenReady().then(() => {
  createWindow();
  createTray();
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});

app.on('activate', () => {
  if (BrowserWindow.getAllWindows().length === 0) createWindow();
});

// IPC handlers
ipcMain.handle('get-tasks', () => tasks);
ipcMain.handle('get-config', () => config);
ipcMain.handle('send-task', async (event, { bridgeKey, taskText }) => {
  const bridge = config.bridges[bridgeKey];
  if (!bridge) {
    return { success: false, error: `Unknown bridge: ${bridgeKey}` };
  }

  const taskId = generateTaskId();
  const task = {
    id: taskId,
    agent: bridge.name,
    prompt: taskText,
    priority: 'normal',
    context_id: 'iris-session',
    status: 'queued',
    result: null,
    error: null,
    created: new Date().toISOString(),
    started: null,
    completed: null
  };
  tasks.push(task);
  saveTasks();

  // Update status to running
  task.status = 'running';
  task.started = new Date().toISOString();
  saveTasks();

  try {
    const result = await sendTaskToBridge(bridge.url, taskText, taskId);
    task.status = result.success ? 'completed' : 'failed';
    task.result = result.result || null;
    task.error = result.error || null;
    task.completed = new Date().toISOString();
    saveTasks();
    return { success: result.success, result: result.result, error: result.error, taskId };
  } catch (e) {
    task.status = 'failed';
    task.error = e.message;
    task.completed = new Date().toISOString();
    saveTasks();
    return { success: false, error: e.message, taskId };
  }
});

ipcMain.handle('get-bridge-status', async () => {
  const results = {};
  for (const [key, bridge] of Object.entries(config.bridges)) {
    try {
      const healthPayload = JSON.stringify({});
      const url = new URL(bridge.url.replace(/\/$/, '') + '/health');
      const opts = {
        hostname: url.hostname,
        port: url.port,
        path: url.pathname || '/health',
        method: 'GET',
        timeout: 5000
      };
      await new Promise((resolve, reject) => {
        const req = http.request(opts, (res) => {
          let d = '';
          res.on('data', c => d += c);
          res.on('end', () => resolve(res.statusCode === 200));
        });
        req.on('error', () => resolve(false));
        req.on('timeout', () => { req.destroy(); resolve(false); });
        req.end();
      });
      results[key] = true;
    } catch (e) {
      results[key] = false;
    }
  }
  return results;
});
