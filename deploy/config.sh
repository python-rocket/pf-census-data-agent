# Shared settings for the GCP scripts. Override any value in the environment
# before running a script, for example: GCP_ZONE=europe-west1-b bash deploy/gcp_vm_setup.sh

if ! command -v gcloud >/dev/null 2>&1; then
  echo "gcloud is not installed." >&2
  exit 1
fi

if [ -z "${GCP_PROJECT_ID:-}" ]; then
  GCP_PROJECT_ID="$(gcloud config get-value project 2>/dev/null || true)"
fi
if [ -z "${GCP_PROJECT_ID}" ] || [ "${GCP_PROJECT_ID}" = "(unset)" ]; then
  echo "No GCP project. Set GCP_PROJECT_ID or run: gcloud config set project PROJECT_ID" >&2
  exit 1
fi

PROJECT_ID="${GCP_PROJECT_ID}"
GCP_ZONE="${GCP_ZONE:-europe-west3-a}"
GCP_REGION="${GCP_REGION:-europe-west3}"
VM_NAME="${VM_NAME:-census-chat-vm}"
MACHINE_TYPE="${MACHINE_TYPE:-e2-medium}"
DISK_SIZE="${DISK_SIZE:-20GB}"
NETWORK="${NETWORK:-census-chat-network}"
TAGS="${TAGS:-census-chat}"
FW_RULE_NAME="${FW_RULE_NAME:-census-chat-ssh}"
REMOTE_DIR="${REMOTE_DIR:-/opt/census-chat}"

gcloud_ssh() {
  gcloud compute ssh "${VM_NAME}" \
    --project "${PROJECT_ID}" \
    --zone "${GCP_ZONE}" \
    --quiet \
    --ssh-flag="-o ServerAliveInterval=30" \
    --ssh-flag="-o ServerAliveCountMax=40" \
    "$@"
}
