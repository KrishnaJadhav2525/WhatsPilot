#!/usr/bin/env bash
# ============================================================================
#  WhatsApp AI Bot – Full Server Setup Script
# ============================================================================
#
#  Target:  Ubuntu 22.04+ on Oracle Cloud Free Tier (ARM or x86)
#  Usage:   sudo bash setup.sh
#
#  This script:
#    1. Updates the system
#    2. Installs Node.js 20.x, Python 3.11, Chromium, and build tools
#    3. Creates a dedicated 'botuser' account
#    4. Clones/copies the project
#    5. Installs npm and pip dependencies
#    6. Downloads the TinyLlama AI model
#    7. Sets up systemd services for 24/7 operation
#    8. Starts everything
#
#  NOTE: Run this script as root (sudo).
# ============================================================================

set -euo pipefail

# ── Colors for output ──────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log()   { echo -e "${GREEN}[+]${NC} $*"; }
warn()  { echo -e "${YELLOW}[!]${NC} $*"; }
error() { echo -e "${RED}[✗]${NC} $*"; exit 1; }
info()  { echo -e "${BLUE}[i]${NC} $*"; }

# ── Check root ─────────────────────────────────────────────────────────
if [ "$(id -u)" -ne 0 ]; then
    error "This script must be run as root.  Use: sudo bash setup.sh"
fi

# ── Variables ──────────────────────────────────────────────────────────
BOT_USER="botuser"
PROJECT_DIR="/home/${BOT_USER}/whatsappchatbot"
VENV_DIR="${PROJECT_DIR}/venv"
MODEL_DIR="${PROJECT_DIR}/models"
MODEL_FILE="tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf"
MODEL_URL="https://huggingface.co/TheBloke/TinyLlama-1.1B-Chat-v1.0-GGUF/resolve/main/${MODEL_FILE}"

echo ""
echo "============================================"
echo "  WhatsApp AI Bot – Server Setup"
echo "============================================"
echo ""

# ── Step 1: System update ──────────────────────────────────────────────
log "Step 1/8: Updating system packages..."
apt-get update -qq
apt-get upgrade -y -qq
log "System updated."

# ── Step 2: Install system dependencies ────────────────────────────────
log "Step 2/8: Installing system dependencies..."

# Build tools needed for llama-cpp-python compilation
apt-get install -y -qq \
    build-essential \
    cmake \
    git \
    wget \
    curl \
    unzip \
    python3 \
    python3-pip \
    python3-venv \
    chromium-browser \
    ca-certificates \
    gnupg

# Install Node.js 20.x via NodeSource
if ! command -v node &> /dev/null; then
    log "Installing Node.js 20.x..."
    curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
    apt-get install -y -qq nodejs
fi

NODE_VERSION=$(node --version)
PYTHON_VERSION=$(python3 --version)
log "Node.js ${NODE_VERSION} installed."
log "${PYTHON_VERSION} installed."
log "Chromium installed at $(which chromium-browser || which chromium)."

# ── Step 3: Create bot user ────────────────────────────────────────────
log "Step 3/8: Creating bot user '${BOT_USER}'..."
if id "${BOT_USER}" &>/dev/null; then
    warn "User '${BOT_USER}' already exists. Skipping."
else
    useradd -m -s /bin/bash "${BOT_USER}"
    log "User '${BOT_USER}' created."
fi

# ── Step 4: Set up project directory ───────────────────────────────────
log "Step 4/8: Setting up project directory..."

# If the project code is in the current directory, copy it
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [ -f "${SCRIPT_DIR}/whatsapp/index.js" ]; then
    log "Found project files at ${SCRIPT_DIR}, copying..."
    mkdir -p "${PROJECT_DIR}"
    cp -r "${SCRIPT_DIR}/whatsapp" "${PROJECT_DIR}/"
    cp -r "${SCRIPT_DIR}/backend" "${PROJECT_DIR}/"
    cp -r "${SCRIPT_DIR}/deploy" "${PROJECT_DIR}/"
    mkdir -p "${PROJECT_DIR}/data"
    mkdir -p "${PROJECT_DIR}/models"
else
    warn "Project files not found at ${SCRIPT_DIR}."
    warn "Please copy the project to ${PROJECT_DIR} manually."
    mkdir -p "${PROJECT_DIR}/whatsapp"
    mkdir -p "${PROJECT_DIR}/backend"
    mkdir -p "${PROJECT_DIR}/deploy"
    mkdir -p "${PROJECT_DIR}/data"
    mkdir -p "${PROJECT_DIR}/models"
fi

chown -R "${BOT_USER}:${BOT_USER}" "${PROJECT_DIR}"
log "Project directory ready at ${PROJECT_DIR}"

# ── Step 5: Install Node.js dependencies ──────────────────────────────
log "Step 5/8: Installing Node.js dependencies..."
cd "${PROJECT_DIR}/whatsapp"
sudo -u "${BOT_USER}" npm install --production
log "Node.js dependencies installed."

# ── Step 6: Set up Python virtual environment ─────────────────────────
log "Step 6/8: Setting up Python environment..."
cd "${PROJECT_DIR}"

if [ ! -d "${VENV_DIR}" ]; then
    sudo -u "${BOT_USER}" python3 -m venv "${VENV_DIR}"
fi

# Install Python dependencies
sudo -u "${BOT_USER}" "${VENV_DIR}/bin/pip" install --upgrade pip -q
sudo -u "${BOT_USER}" "${VENV_DIR}/bin/pip" install -r "${PROJECT_DIR}/backend/requirements.txt" -q

log "Python dependencies installed."

# ── Step 7: Download AI model ─────────────────────────────────────────
log "Step 7/8: Downloading AI model..."

if [ -f "${MODEL_DIR}/${MODEL_FILE}" ]; then
    warn "Model already exists at ${MODEL_DIR}/${MODEL_FILE}. Skipping download."
else
    log "Downloading TinyLlama 1.1B (Q4_K_M) – ~670 MB..."
    log "URL: ${MODEL_URL}"
    sudo -u "${BOT_USER}" wget -q --show-progress -O "${MODEL_DIR}/${MODEL_FILE}" "${MODEL_URL}"
    log "Model downloaded successfully."
fi

MODEL_SIZE=$(du -h "${MODEL_DIR}/${MODEL_FILE}" | cut -f1)
log "Model file: ${MODEL_FILE} (${MODEL_SIZE})"

# ── Step 8: Install systemd services ──────────────────────────────────
log "Step 8/8: Installing systemd services..."

# Copy service files
cp "${PROJECT_DIR}/deploy/ai-backend.service" /etc/systemd/system/
cp "${PROJECT_DIR}/deploy/whatsapp-bot.service" /etc/systemd/system/

# Update the Chromium path in Puppeteer (detect the correct binary)
CHROMIUM_PATH=$(which chromium-browser 2>/dev/null || which chromium 2>/dev/null || echo "/usr/bin/chromium-browser")
info "Chromium binary: ${CHROMIUM_PATH}"

# Reload systemd and enable services
systemctl daemon-reload
systemctl enable ai-backend.service
systemctl enable whatsapp-bot.service

log "Services installed and enabled."

# ── Start services ─────────────────────────────────────────────────────
log "Starting services..."

systemctl start ai-backend.service
sleep 3  # Give the backend time to start

systemctl start whatsapp-bot.service

echo ""
echo "============================================"
echo "  ✅ Setup Complete!"
echo "============================================"
echo ""
info "Next steps:"
echo "  1. Watch the QR code:  sudo journalctl -u whatsapp-bot -f"
echo "  2. Scan the QR code with your phone"
echo "  3. Send a message to test: /ai Hello!"
echo ""
info "Useful commands:"
echo "  Status:   sudo systemctl status whatsapp-bot ai-backend"
echo "  Logs:     sudo journalctl -u whatsapp-bot -f"
echo "  Restart:  sudo systemctl restart whatsapp-bot ai-backend"
echo "  Stop:     sudo systemctl stop whatsapp-bot ai-backend"
echo ""
info "Project directory: ${PROJECT_DIR}"
info "Database:          ${PROJECT_DIR}/data/bot.db"
info "Session data:      ${PROJECT_DIR}/whatsapp/.wwebjs_auth/"
echo ""
