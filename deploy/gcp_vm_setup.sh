#!/bin/bash

# Create the Census chat VM, with Docker installed on first boot.
# The firewall allows SSH only. ngrok, started by deploy/gcp_vm_deploy.sh,
# dials out, so port 8501 stays closed.
#
#   bash deploy/gcp_vm_setup.sh
#
# Uses the active gcloud project, or GCP_PROJECT_ID. Re-running skips anything
# that already exists.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=config.sh
source "${SCRIPT_DIR}/config.sh"

if ! gcloud auth print-access-token --quiet >/dev/null 2>&1; then
  echo "gcloud is not authenticated. Run: gcloud auth login" >&2
  exit 1
fi

STARTUP_SCRIPT=$(cat <<'EOF'
#!/bin/bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
if ! command -v docker >/dev/null 2>&1; then
  apt-get update -y
  apt-get install -y ca-certificates curl gnupg lsb-release
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/debian/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
  chmod a+r /etc/apt/keyrings/docker.gpg
  echo \
    "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/debian \
    $(lsb_release -cs) stable" | tee /etc/apt/sources.list.d/docker.list > /dev/null
  apt-get update -y
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
if ! command -v curl >/dev/null 2>&1; then
  apt-get update -y
  apt-get install -y curl
fi
systemctl enable docker
systemctl start docker
EOF
)

echo "Project ${PROJECT_ID}, zone ${GCP_ZONE}, VM ${VM_NAME} (${MACHINE_TYPE})."

gcloud services enable compute.googleapis.com --project "${PROJECT_ID}"

if ! gcloud compute networks describe "${NETWORK}" --project "${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud compute networks create "${NETWORK}" --project "${PROJECT_ID}" --subnet-mode=auto
else
  echo "Network ${NETWORK} already exists."
fi

# Open SSH before the VM exists so the first connection is not racing the rule.
if ! gcloud compute firewall-rules describe "${FW_RULE_NAME}" --project "${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud compute firewall-rules create "${FW_RULE_NAME}" \
    --project "${PROJECT_ID}" \
    --direction=INGRESS \
    --priority=1000 \
    --network "${NETWORK}" \
    --action=ALLOW \
    --rules "tcp:22" \
    --source-ranges=0.0.0.0/0 \
    --target-tags "${TAGS}"
else
  echo "Firewall rule ${FW_RULE_NAME} already exists."
fi

if gcloud compute instances describe "${VM_NAME}" --project "${PROJECT_ID}" --zone "${GCP_ZONE}" >/dev/null 2>&1; then
  echo "VM ${VM_NAME} already exists."
  STATUS="$(gcloud compute instances describe "${VM_NAME}" --project "${PROJECT_ID}" --zone "${GCP_ZONE}" --format='value(status)')"
  if [ "${STATUS}" != "RUNNING" ]; then
    echo "Starting ${VM_NAME}..."
    gcloud compute instances start "${VM_NAME}" --project "${PROJECT_ID}" --zone "${GCP_ZONE}" --quiet
  fi
else
  gcloud compute instances create "${VM_NAME}" \
    --project "${PROJECT_ID}" \
    --zone "${GCP_ZONE}" \
    --machine-type "${MACHINE_TYPE}" \
    --image-family "debian-12" \
    --image-project "debian-cloud" \
    --boot-disk-size "${DISK_SIZE}" \
    --tags "${TAGS}" \
    --network "${NETWORK}" \
    --metadata startup-script="${STARTUP_SCRIPT}"
fi

echo "Waiting for Docker on the VM. The first boot installs it, which takes a few minutes."
ready=0
for _ in $(seq 1 40); do
  if gcloud_ssh --command "sudo docker info" >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 15
done
if [ "${ready}" -ne 1 ]; then
  echo "Docker did not become ready. On the VM, check: sudo journalctl -u google-startup-scripts.service" >&2
  exit 1
fi

echo "VM is ready. Deploy with: bash deploy/gcp_vm_deploy.sh"
echo "Delete it later with:"
echo "  gcloud compute instances delete ${VM_NAME} --project ${PROJECT_ID} --zone ${GCP_ZONE}"
