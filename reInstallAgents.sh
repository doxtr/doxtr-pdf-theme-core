#!/bin/bash

# This script is used to re-install the AI agents on the machines.
BASE_FOLDER="/workspaces/docs"
BASHRC_FILE="/root/.bashrc"
PI_AGENT_VERSION="0.85.1"
PI_PROVIDER_KIRO_VERSION="0.8.1"
PI_PROVIDER_KIRO_FOLDER="/root/.pi/agent/npm/node_modules/pi-provider-kiro"
PATCH_FILE="$BASE_FOLDER/.tools/kiro-eu-central-1-fix.patch"
export PATH="$HOME/.local/bin:$PATH"

# Install Kiro Agent
curl -fsSL https://cli.kiro.dev/install | bash

# Install pi-agent
# curl -fsSL https://pi.dev/install.sh | sh
npm install -g --save-exact @earendil-works/pi-coding-agent@$PI_AGENT_VERSION

# Install pi-provider-kiro extension
pi install npm:pi-provider-kiro@$PI_PROVIDER_KIRO_VERSION

# Add subagent support
pi install npm:pi-subagents@0.76.1

# Patch pi-provider-kiro to remove selection bug
apt update
apt install -y patch
cd "$PI_PROVIDER_KIRO_FOLDER"
patch -p4 < "$PATCH_FILE"

# Add the necessary environment variables to .bashrc
cat "$BASE_FOLDER/.tools/add_to_bashrc" >> /root/.bashrc

# Final message to user to run kiro-cli login and finally start the pi agent with `pi`
echo "[SUCCESS] All done! Please run 'kiro-cli login' to authenticate, then start the pi agent with 'pi'."
echo "Note: Once pi is started, make sure to run '/login', then select subscription->kiro, within the pi shell to authenticate the agent with your credentials that you entered with the kiro-cli login command."

echo -en "\n[INFO] START A NEW SHELL TO LOAD THE NEW CONFIGURATION.\n\n"
