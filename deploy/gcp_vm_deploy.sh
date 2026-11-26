#!/bin/bash

# Copy this project to the VM, build the image there, and start Streamlit plus ngrok.
#
#   bash deploy/gcp_vm_deploy.sh
#
# Requires deploy/gcp_vm_setup.sh to have created the VM, and a local .env with
# NGROK_AUTHTOKEN, APP_USERNAME, APP_PASSWORD, and the Snowflake and OpenAI keys.
# Set NGROK_DOMAIN to a reserved hostname to keep the same public address.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
# shellcheck source=config.sh
source "${SCRIPT_DIR}/config.sh"

LOCAL_ENV="${ROOT}/.env"
ARCHIVE="$(mktemp -t census-chat.XXXXXX.tgz)"
NGROK_FILE="$(mktemp -t census-ngrok.XXXXXX.yml)"
trap 'rm -f "${ARCHIVE}" "${NGROK_FILE}"' EXIT

if [ ! -f "${LOCAL_ENV}" ]; then
  echo "Missing ${LOCAL_ENV}. Copy .env.example to .env and fill it in." >&2
  exit 1
fi

require_env() {
  local key="$1"
  if ! grep -qE "^${key}=[^[:space:]].*" "${LOCAL_ENV}"; then
    echo "${key} is empty in .env." >&2
    exit 1
  fi
}

require_env NGROK_AUTHTOKEN
require_env APP_USERNAME
require_env APP_PASSWORD
require_env OPENAI_API_KEY
require_env SNOWFLAKE_ACCOUNT
require_env SNOWFLAKE_USER
require_env SNOWFLAKE_PASSWORD
require_env SNOWFLAKE_WAREHOUSE
require_env SNOWFLAKE_ROLE
require_env SNOWFLAKE_DATABASE

NGROK_DOMAIN="$(grep -E '^NGROK_DOMAIN=' "${LOCAL_ENV}" | tail -1 | cut -d= -f2- | tr -d '"' | tr -d "'" | tr -d '[:space:]' || true)"
NGROK_DOMAIN="${NGROK_DOMAIN#https://}"
NGROK_DOMAIN="${NGROK_DOMAIN#http://}"
NGROK_DOMAIN="${NGROK_DOMAIN%%/*}"
if [ -n "${NGROK_DOMAIN}" ] && [[ ! "${NGROK_DOMAIN}" =~ ^[A-Za-z0-9.-]+$ ]]; then
  echo "NGROK_DOMAIN must be a hostname, for example census-demo.ngrok.app." >&2
  exit 1
fi

if ! gcloud compute instances describe "${VM_NAME}" --project "${PROJECT_ID}" --zone "${GCP_ZONE}" >/dev/null 2>&1; then
  echo "VM ${VM_NAME} does not exist. Run: bash deploy/gcp_vm_setup.sh" >&2
  exit 1
fi

STATUS="$(gcloud compute instances describe "${VM_NAME}" --project "${PROJECT_ID}" --zone "${GCP_ZONE}" --format='value(status)')"
if [ "${STATUS}" != "RUNNING" ]; then
  echo "Starting ${VM_NAME}..."
  gcloud compute instances start "${VM_NAME}" --project "${PROJECT_ID}" --zone "${GCP_ZONE}" --quiet
fi

echo "Waiting for Docker..."
ready=0
for _ in $(seq 1 40); do
  if gcloud_ssh --command "sudo docker info" >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 15
done
if [ "${ready}" -ne 1 ]; then
  echo "Docker is not running on ${VM_NAME}. Run: bash deploy/gcp_vm_setup.sh" >&2
  exit 1
fi

echo "Packing the app..."
COPYFILE_DISABLE=1 tar -czf "${ARCHIVE}" \
  --exclude '.git' \
  --exclude '.venv' \
  --exclude '.cache' \
  --exclude '.langgraph_api' \
  --exclude '.pytest_cache' \
  --exclude '__pycache__' \
  --exclude '.DS_Store' \
  --exclude 'intern' \
  --exclude 'tests' \
  --exclude 'evals' \
  --exclude 'docs' \
  --exclude 'tmp' \
  --exclude 'deploy' \
  --exclude '.env' \
  --exclude 'ngrok.yml' \
  -C "${ROOT}" .

{
  echo "version: 3"
  echo "agent:"
  echo "  web_addr: 0.0.0.0:4040"
  echo "  web_allow_hosts:"
  echo "    - 127.0.0.1"
  echo "    - localhost"
  echo "endpoints:"
  echo "  - name: chat"
  if [ -n "${NGROK_DOMAIN}" ]; then
    echo "    url: https://${NGROK_DOMAIN}"
  fi
  echo "    upstream:"
  echo "      url: http://chat:8501"
} > "${NGROK_FILE}"

echo "Uploading to ${REMOTE_DIR}..."
gcloud_ssh --command "sudo mkdir -p '${REMOTE_DIR}/.cache' && sudo chown -R \"\$(whoami):\$(whoami)\" '${REMOTE_DIR}' && if [ -d '${REMOTE_DIR}/ngrok.yml' ]; then rm -rf '${REMOTE_DIR}/ngrok.yml'; fi"
gcloud compute scp --project "${PROJECT_ID}" --zone "${GCP_ZONE}" --quiet \
  "${ARCHIVE}" "${VM_NAME}:/tmp/census-chat.tgz"
gcloud compute scp --project "${PROJECT_ID}" --zone "${GCP_ZONE}" --quiet \
  "${LOCAL_ENV}" "${VM_NAME}:${REMOTE_DIR}/.env"
gcloud compute scp --project "${PROJECT_ID}" --zone "${GCP_ZONE}" --quiet \
  "${NGROK_FILE}" "${VM_NAME}:${REMOTE_DIR}/ngrok.yml"
gcloud_ssh --command "tar --no-same-owner -xzf /tmp/census-chat.tgz -C '${REMOTE_DIR}' && rm -f /tmp/census-chat.tgz && chmod 600 '${REMOTE_DIR}/.env' && chmod 644 '${REMOTE_DIR}/ngrok.yml'"

echo "Building and starting containers. The first build installs Python packages and can take several minutes."
gcloud_ssh --command "cd '${REMOTE_DIR}' && sudo docker compose up -d --build --remove-orphans && sudo docker image prune -f"

echo "Waiting for the ngrok address..."
PUBLIC_URL=""
for _ in $(seq 1 24); do
  PUBLIC_URL="$(gcloud_ssh --command "curl -sf http://127.0.0.1:4040/api/tunnels | grep -o 'https://[^\" ]*' | head -1" || true)"
  if [ -n "${PUBLIC_URL}" ]; then
    break
  fi
  sleep 5
done

if [ -z "${PUBLIC_URL}" ]; then
  echo "Containers are up, but the public address was not ready yet. Read the ngrok log with:" >&2
  echo "  gcloud compute ssh ${VM_NAME} --project ${PROJECT_ID} --zone ${GCP_ZONE} --command 'cd ${REMOTE_DIR} && sudo docker compose logs ngrok'" >&2
  exit 1
fi

echo "Census chat is public at ${PUBLIC_URL}"
echo "Log in with APP_USERNAME. Follow the logs with:"
echo "  gcloud compute ssh ${VM_NAME} --project ${PROJECT_ID} --zone ${GCP_ZONE} --command 'cd ${REMOTE_DIR} && sudo docker compose logs -f'"
