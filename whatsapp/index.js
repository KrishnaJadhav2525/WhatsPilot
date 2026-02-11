/**
 * index.js – WhatsApp Web automation layer using whatsapp-web.js
 *
 * ARCHITECTURE:
 * This is the "front door" of the bot.  It does three things:
 *   1. Connects to WhatsApp Web via a headless Chromium browser
 *   2. Listens for incoming messages
 *   3. Forwards them to the Python backend via HTTP, then sends the reply
 *
 * SESSION PERSISTENCE:
 *   The LocalAuth strategy stores session data in .wwebjs_auth/.
 *   After the first QR scan, the session persists across restarts.
 *   WhatsApp's multi-device protocol keeps the session valid for ~14 days
 *   even if your phone goes offline.
 *
 * AUTO-RECONNECT:
 *   whatsapp-web.js emits 'disconnected' events.  On disconnection,
 *   we wait 10 seconds and re-initialize the client.  systemd also
 *   restarts the entire process if it crashes.
 *
 * OUTGOING MESSAGES:
 *   A tiny Express-like HTTP server runs on port 5051 so the Python
 *   backend can ask this layer to send messages (used by the reminder
 *   scheduler).
 */

const { Client, LocalAuth } = require('whatsapp-web.js');
const qrcode = require('qrcode-terminal');
const axios = require('axios');
const http = require('http');

// ── Configuration ──────────────────────────────────────────────────────

const BACKEND_URL = 'http://127.0.0.1:5050/process';
const SEND_SERVER_PORT = 5051;
const RECONNECT_DELAY_MS = 10000;   // 10 seconds before reconnect attempt
const REQUEST_TIMEOUT_MS = 120000;  // 2 minutes – AI inference can be slow

// ── WhatsApp Client ────────────────────────────────────────────────────

const client = new Client({
    authStrategy: new LocalAuth({
        dataPath: './.wwebjs_auth'   // session stored here
    }),
    puppeteer: {
        headless: true,
        args: [
            '--no-sandbox',           // required on Linux servers
            '--disable-setuid-sandbox',
            '--disable-dev-shm-usage', // use /tmp instead of /dev/shm (low RAM)
            '--disable-gpu',
            '--disable-extensions',
            '--disable-software-rasterizer',
            '--single-process',       // reduce memory footprint
        ],
    },
    webVersionCache: {
        type: 'remote',
        remotePath: 'https://raw.githubusercontent.com/nicamedrano/nicamedrano.github.io/master/AmbientaBot/wwebjs-cache/',
    },
});

// ── Events ─────────────────────────────────────────────────────────────

/**
 * QR Code Event
 * Fired when a QR code needs to be scanned for authentication.
 * On first run, or if the session expires, this displays the QR in the
 * terminal.  Scan it with your phone's WhatsApp → Linked Devices.
 */
client.on('qr', (qr) => {
    console.log('\n' + '='.repeat(60));
    console.log('  📱 SCAN THIS QR CODE WITH YOUR WHATSAPP');
    console.log('  WhatsApp → Settings → Linked Devices → Link a Device');
    console.log('='.repeat(60) + '\n');
    qrcode.generate(qr, { small: true });
    console.log('\nWaiting for scan...\n');
});

/**
 * Authenticated Event
 * Session was restored from disk – no QR scan needed.
 */
client.on('authenticated', () => {
    console.log('✅ Session authenticated (restored from disk).');
});

/**
 * Ready Event
 * Client is fully connected and ready to send/receive messages.
 */
client.on('ready', () => {
    console.log('\n' + '='.repeat(60));
    console.log('  🤖 WhatsApp AI Bot is ONLINE');
    console.log('  Listening for messages...');
    console.log('='.repeat(60) + '\n');
});

/**
 * Message Event
 * Fired for every incoming message.  We skip group messages, status
 * broadcasts, and messages from the bot itself, then forward the
 * message to the Python backend for processing.
 */
client.on('message', async (msg) => {
    try {
        // Skip group messages – only handle private chats
        const chat = await msg.getChat();
        if (chat.isGroup) return;

        // Skip status broadcasts
        if (msg.from === 'status@broadcast') return;

        // Skip empty messages and media-only messages
        if (!msg.body || msg.body.trim() === '') return;

        const phone = msg.from;    // e.g. "919876543210@c.us"
        const body = msg.body.trim();

        console.log(`📩 Message from ...${phone.slice(-8)}: ${body.substring(0, 80)}`);

        // Send to Python backend for processing
        const response = await axios.post(BACKEND_URL, {
            phone: phone,
            message: body,
        }, {
            timeout: REQUEST_TIMEOUT_MS,
        });

        const reply = response.data.reply;

        // If the backend returns a reply, send it back
        if (reply) {
            await msg.reply(reply);
            console.log(`📤 Replied (${reply.length} chars): ${reply.substring(0, 80)}`);
        }

    } catch (error) {
        console.error('❌ Error processing message:', error.message);

        // Send a user-friendly error message
        try {
            await msg.reply(
                '⚠️ Sorry, I encountered an error processing your message. ' +
                'Please try again in a moment.'
            );
        } catch (replyError) {
            console.error('❌ Failed to send error reply:', replyError.message);
        }
    }
});

/**
 * Disconnected Event
 * Attempt to reconnect after a delay.
 */
client.on('disconnected', (reason) => {
    console.warn(`⚠️ Client disconnected: ${reason}`);
    console.log(`🔄 Reconnecting in ${RECONNECT_DELAY_MS / 1000} seconds...`);
    setTimeout(() => {
        console.log('🔄 Attempting reconnection...');
        client.initialize().catch((err) => {
            console.error('❌ Reconnection failed:', err.message);
            console.log('Exiting – systemd will restart the process.');
            process.exit(1);
        });
    }, RECONNECT_DELAY_MS);
});

/**
 * Auth Failure Event
 * Session is invalid and needs a fresh QR scan.
 */
client.on('auth_failure', (msg) => {
    console.error('❌ Authentication failed:', msg);
    console.log('Delete the .wwebjs_auth folder and restart to get a new QR code.');
});

// ── Outgoing Message Server ────────────────────────────────────────────
/**
 * A tiny HTTP server that accepts POST /send requests from the Python
 * backend (used by the reminder scheduler to send messages).
 *
 * Expected JSON body:
 *   { "phone": "919876543210@c.us", "message": "Your reminder!" }
 */
const sendServer = http.createServer(async (req, res) => {
    if (req.method === 'POST' && req.url === '/send') {
        let body = '';
        req.on('data', (chunk) => (body += chunk));
        req.on('end', async () => {
            try {
                const data = JSON.parse(body);
                if (!data.phone || !data.message) {
                    res.writeHead(400, { 'Content-Type': 'application/json' });
                    res.end(JSON.stringify({ error: 'Missing phone or message' }));
                    return;
                }

                await client.sendMessage(data.phone, data.message);
                console.log(`📤 Sent to ...${data.phone.slice(-8)}: ${data.message.substring(0, 60)}`);

                res.writeHead(200, { 'Content-Type': 'application/json' });
                res.end(JSON.stringify({ status: 'sent' }));
            } catch (err) {
                console.error('❌ Failed to send message:', err.message);
                res.writeHead(500, { 'Content-Type': 'application/json' });
                res.end(JSON.stringify({ error: err.message }));
            }
        });
    } else if (req.method === 'GET' && req.url === '/health') {
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ status: 'ok', service: 'whatsapp-layer' }));
    } else {
        res.writeHead(404);
        res.end('Not found');
    }
});

// ── Start ──────────────────────────────────────────────────────────────

console.log('\n🚀 Starting WhatsApp AI Bot...');
console.log('   Backend URL:', BACKEND_URL);
console.log('   Send server port:', SEND_SERVER_PORT);
console.log('   Session path: .wwebjs_auth/\n');

// Start the outgoing message server
sendServer.listen(SEND_SERVER_PORT, '127.0.0.1', () => {
    console.log(`📡 Send server listening on port ${SEND_SERVER_PORT}`);
});

// Initialize the WhatsApp client (triggers QR or session restore)
client.initialize().catch((err) => {
    console.error('❌ Failed to initialize client:', err.message);
    process.exit(1);
});

// ── Graceful Shutdown ──────────────────────────────────────────────────

process.on('SIGINT', async () => {
    console.log('\n🛑 Shutting down gracefully...');
    sendServer.close();
    await client.destroy();
    process.exit(0);
});

process.on('SIGTERM', async () => {
    console.log('\n🛑 Received SIGTERM, shutting down...');
    sendServer.close();
    await client.destroy();
    process.exit(0);
});
