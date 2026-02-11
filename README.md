# 🤖 WhatsApp AI Automation Bot

A fully online, 24/7 personal WhatsApp AI assistant that runs on a free cloud VM with no paid APIs.

---

## 📐 Architecture

```
Cloud VM (Oracle Cloud Free Tier – ARM)
├── whatsapp/           ← Node.js: WhatsApp Web automation
│   ├── index.js        ← Headless Chromium + whatsapp-web.js
│   └── .wwebjs_auth/   ← Session persistence (auto-created)
├── backend/            ← Python: AI + business logic
│   ├── app.py          ← Flask API (port 5050)
│   ├── ai_engine.py    ← TinyLlama 1.1B via llama.cpp
│   ├── commands.py     ← /ai, /remind, /note, /tasks
│   ├── scheduler.py    ← APScheduler for reminders
│   └── database.py     ← SQLite storage
├── models/             ← AI model file (~670 MB)
├── data/               ← SQLite database
└── deploy/             ← systemd services + setup script
```

**Message flow:**
```
WhatsApp message → Headless Chrome → whatsapp-web.js → HTTP POST →
Flask API → Command router / AI engine → HTTP response → WhatsApp reply
```

---

## 🧠 AI Model: TinyLlama 1.1B Chat (Q4_K_M)

| Property | Value |
|----------|-------|
| Parameters | 1.1 billion |
| Quantization | Q4_K_M (4-bit) |
| File size | ~670 MB |
| RAM usage | ~400 MB |
| Inference speed | 2–8 seconds (CPU) |
| Format | ChatML |

**Why TinyLlama?** It's the smallest model that produces coherent chat responses. At 4-bit quantization, it fits comfortably in 1 GB of RAM, leaving room for Chromium and the OS. Larger models (7B+) need 4+ GB RAM and are too slow on 1-2 CPU cores.

---

## 💬 Commands

| Command | Description | Example |
|---------|-------------|---------|
| `/ai <msg>` | Ask the AI anything | `/ai What is Python?` |
| `/remind <time> <msg>` | Set a reminder | `/remind 30m Call the dentist` |
| `/note <text>` | Save a note | `/note Buy groceries` |
| `/note list` | View all notes | `/note list` |
| `/note delete <id>` | Delete a note | `/note delete 3` |
| `/tasks add <text>` | Add a task | `/tasks add Fix the bug` |
| `/tasks list` | View all tasks | `/tasks list` |
| `/tasks done <id>` | Complete a task | `/tasks done 1` |
| `/help` | Show all commands | `/help` |

**Auto-reply:** Any message without a command prefix gets an AI response automatically (configurable in `config.py`).

**Reminder time formats:** `30s` (seconds), `5m` (minutes), `2h` (hours), `1d` (days)

---

## ☁️ Deployment Guide

### Prerequisites

- An **Oracle Cloud** free account ([sign up](https://cloud.oracle.com/free))
- A **WhatsApp account** with linked devices available
- SSH access to your cloud VM

### Step 1: Create a Free Cloud VM

1. Log into Oracle Cloud Console
2. Go to **Compute → Instances → Create Instance**
3. Choose:
   - **Image:** Ubuntu 22.04
   - **Shape:** VM.Standard.A1.Flex (ARM) — **4 OCPU, 24 GB RAM free!**
   - Or: VM.Standard.E2.1.Micro (x86) — 1 OCPU, 1 GB RAM (tighter)
4. Add your SSH public key
5. Create the instance and note the public IP

### Step 2: Connect to Your VM

```bash
ssh ubuntu@<YOUR_VM_IP>
```

### Step 3: Upload the Project

From your local machine:
```bash
scp -r ./whatsappchatbot ubuntu@<YOUR_VM_IP>:/home/ubuntu/
```

### Step 4: Run the Setup Script

```bash
cd /home/ubuntu/whatsappchatbot
sudo bash deploy/setup.sh
```

This script automatically:
- Updates the system
- Installs Node.js 20.x, Python 3, Chromium, build tools
- Creates a `botuser` account
- Installs npm and pip dependencies
- Downloads the TinyLlama model (~670 MB)
- Installs and enables systemd services
- Starts everything

### Step 5: Scan the QR Code

Watch the WhatsApp layer's logs:
```bash
sudo journalctl -u whatsapp-bot -f
```

A QR code will appear in the terminal. Scan it with:
**WhatsApp → Settings → Linked Devices → Link a Device**

After scanning, the bot is live! 🎉

---

## 🔐 WhatsApp Login & Session

### How Session Works

1. **First login:** A QR code appears in the terminal. Scanning it links your WhatsApp to the bot's headless browser.
2. **Session storage:** Credentials are saved in `whatsapp/.wwebjs_auth/`. This survives restarts.
3. **Multi-device:** WhatsApp's multi-device protocol keeps the session valid for ~14 days, even if your phone goes offline.
4. **Auto-reconnect:** If the WebSocket drops, the bot waits 10 seconds and reconnects automatically. If that fails, systemd restarts the process.

### Avoiding Re-login

- **Never delete** the `.wwebjs_auth/` folder unless you need a fresh login
- The session persists across restarts, reboots, and code updates
- Back up `.wwebjs_auth/` periodically: `tar -czf session-backup.tar.gz .wwebjs_auth/`

---

## 🧪 Testing

### 1. First Login
```bash
sudo journalctl -u whatsapp-bot -f
# → QR code should appear
# → Scan with phone → Look for "Bot is ONLINE" message
```

### 2. First Message
Send `/help` to yourself on WhatsApp. The bot should reply with the command list.

### 3. AI Reply
Send `/ai Hello, who are you?` — expect an AI-generated response in 2-8 seconds.

### 4. Auto-Reply
Send any message without a `/` prefix — the AI should reply automatically.

### 5. Reminder
```
/remind 1m This is a test reminder
```
Wait ~60 seconds — you should receive a ⏰ reminder message.

### 6. Notes & Tasks
```
/note Buy milk
/note list
/tasks add Fix the login page
/tasks list
/tasks done 1
```

### 7. Server Restart
```bash
sudo systemctl restart whatsapp-bot ai-backend
# → Bot should reconnect WITHOUT a new QR scan
sudo journalctl -u whatsapp-bot -f
# → Look for "Session authenticated (restored from disk)"
```

### 8. Crash Recovery
```bash
# Kill the process manually
sudo kill $(pgrep -f "node index.js")
# → systemd should restart it within 10 seconds
sudo systemctl status whatsapp-bot
```

### 9. Full Reboot
```bash
sudo reboot
# → After reboot, both services start automatically
# → SSH back in and check:
sudo systemctl status whatsapp-bot ai-backend
```

---

## 🛠 Useful Commands

| Action | Command |
|--------|---------|
| Check status | `sudo systemctl status whatsapp-bot ai-backend` |
| View WhatsApp logs | `sudo journalctl -u whatsapp-bot -f` |
| View backend logs | `sudo journalctl -u ai-backend -f` |
| Restart both | `sudo systemctl restart ai-backend whatsapp-bot` |
| Stop both | `sudo systemctl stop whatsapp-bot ai-backend` |
| Re-scan QR | Delete `.wwebjs_auth/`, restart whatsapp-bot |

---

## ⚡ Optimization Tips

### Reduce RAM Usage
- In `backend/config.py`, reduce `MODEL_CONTEXT_SIZE` from 1024 to 512
- Reduce `MODEL_MAX_TOKENS` from 256 to 128
- Set `MODEL_THREADS` to 1 on a single-core VM

### Faster Responses
- Use a smaller quantization: `Q4_0` instead of `Q4_K_M` (smaller, slightly less quality)
- Reduce `MODEL_MAX_TOKENS` for shorter replies

### Save Disk Space
- Clear npm cache: `npm cache clean --force`
- Clear pip cache: `pip cache purge`

### Monitor Resources
```bash
# RAM usage
free -h

# CPU and per-process usage
htop

# Disk usage
df -h
du -sh /home/botuser/whatsappchatbot/*
```

### Disable Auto-Reply
In `backend/config.py`, set `AUTO_REPLY_ENABLED = False` to only respond to `/commands`.

---

## 🔧 Troubleshooting

| Problem | Solution |
|---------|----------|
| QR code doesn't appear | Check `chromium-browser` is installed. Run `which chromium-browser` |
| "Model not found" error | Ensure the model exists at `models/tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf` |
| Bot goes offline repeatedly | Check RAM with `free -h` — may need to lower `MODEL_CONTEXT_SIZE` |
| Session expires | Scan QR again. Keep your phone online at least once every 14 days |
| Slow AI responses | Reduce `MODEL_MAX_TOKENS`. On 1 core, expect 5-10 second replies |
| Backend not reachable | Check it's running: `curl http://127.0.0.1:5050/health` |
| Chromium crash | Add `--disable-features=VizDisplayCompositor` to Puppeteer args |
| Port already in use | `sudo lsof -i :5050` and `sudo lsof -i :5051` to find conflicts |

---

## 📊 Resource Usage (Expected)

| Component | RAM | CPU | Disk |
|-----------|-----|-----|------|
| Chromium (headless) | ~200 MB | Low (idle) | ~0 |
| TinyLlama model | ~400 MB | High (during inference) | ~670 MB |
| Node.js + Python | ~100 MB | Low | ~200 MB |
| npm + pip packages | — | — | ~500 MB |
| **Total** | **~700 MB** | **Variable** | **~1.5 GB** |

---

## 📄 License

This project is for personal use and learning purposes only. It uses WhatsApp Web automation which is against WhatsApp's Terms of Service — use at your own risk for personal automation only.
