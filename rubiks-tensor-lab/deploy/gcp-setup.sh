#!/usr/bin/env bash
# One-time Google Cloud setup for deploying the Tensor Lab data API to Cloud Run from GitHub Actions,
# with Workload Identity Federation: GitHub proves who it is with a short-lived OIDC token, so no
# service-account key is ever created or stored.
#
# Run it in Google Cloud Shell (https://shell.cloud.google.com), signed in as a project owner:
#   bash gcp-setup.sh PROJECT_ID [REGION]
# REGION defaults to africa-south1 (Johannesburg, the Cloud Run region closest to Kampala).
# It is safe to run again: every step checks what already exists.
set -euo pipefail

PROJECT_ID="${1:?usage: bash gcp-setup.sh PROJECT_ID [REGION]}"
REGION="${2:-africa-south1}"
GITHUB_REPO="katahoirekenneth-afk/website-rubiks"   # only this repository's main branch may deploy
REPO="tensorlab"                 # Artifact Registry repository for the image
POOL="github"                    # Workload Identity pool
PROVIDER="github-actions"        # its OIDC provider
DEPLOYER="tensorlab-deployer"    # what GitHub Actions acts as
RUNTIME="tensorlab-api-runtime"  # what the running API acts as: no roles at all

gcloud config set project "$PROJECT_ID" >/dev/null
NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"

if [ "$(gcloud billing projects describe "$PROJECT_ID" --format='value(billingEnabled)' 2>/dev/null)" != "True" ]; then
  echo "Billing is not enabled on $PROJECT_ID. Cloud Run needs a billing account linked to the project:"
  echo "  https://console.cloud.google.com/billing/linkedaccount?project=$PROJECT_ID"
  exit 1
fi

echo "Enabling APIs (Cloud Run, Artifact Registry, IAM credentials, STS)..."
gcloud services enable run.googleapis.com artifactregistry.googleapis.com iamcredentials.googleapis.com sts.googleapis.com

if ! gcloud artifacts repositories describe "$REPO" --location "$REGION" >/dev/null 2>&1; then
  gcloud artifacts repositories create "$REPO" --repository-format=docker --location "$REGION" \
    --description="Rubik's Tensor Lab data API images"
fi

for SA in "$DEPLOYER" "$RUNTIME"; do
  if ! gcloud iam service-accounts describe "$SA@$PROJECT_ID.iam.gserviceaccount.com" >/dev/null 2>&1; then
    gcloud iam service-accounts create "$SA" --display-name "$SA"
  fi
done
DEPLOYER_SA="$DEPLOYER@$PROJECT_ID.iam.gserviceaccount.com"
RUNTIME_SA="$RUNTIME@$PROJECT_ID.iam.gserviceaccount.com"

echo "Granting the deployer only what a deploy needs..."
gcloud projects add-iam-policy-binding "$PROJECT_ID" --member "serviceAccount:$DEPLOYER_SA" --role roles/run.admin --condition=None >/dev/null
gcloud artifacts repositories add-iam-policy-binding "$REPO" --location "$REGION" \
  --member "serviceAccount:$DEPLOYER_SA" --role roles/artifactregistry.writer >/dev/null
gcloud iam service-accounts add-iam-policy-binding "$RUNTIME_SA" \
  --member "serviceAccount:$DEPLOYER_SA" --role roles/iam.serviceAccountUser >/dev/null

if ! gcloud iam workload-identity-pools describe "$POOL" --location global >/dev/null 2>&1; then
  gcloud iam workload-identity-pools create "$POOL" --location global --display-name "GitHub Actions"
fi
if ! gcloud iam workload-identity-pools providers describe "$PROVIDER" --location global --workload-identity-pool "$POOL" >/dev/null 2>&1; then
  gcloud iam workload-identity-pools providers create-oidc "$PROVIDER" --location global --workload-identity-pool "$POOL" \
    --display-name "GitHub Actions OIDC" --issuer-uri "https://token.actions.githubusercontent.com" \
    --attribute-mapping "google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref" \
    --attribute-condition "assertion.repository == '$GITHUB_REPO' && assertion.ref == 'refs/heads/main'"
fi
gcloud iam service-accounts add-iam-policy-binding "$DEPLOYER_SA" --role roles/iam.workloadIdentityUser \
  --member "principalSet://iam.googleapis.com/projects/$NUMBER/locations/global/workloadIdentityPools/$POOL/attribute.repository/$GITHUB_REPO" >/dev/null

WIF="projects/$NUMBER/locations/global/workloadIdentityPools/$POOL/providers/$PROVIDER"
cat <<OUT

Done. These are identifiers, not secrets. Set them as GitHub repository variables
(Settings > Secrets and variables > Actions > Variables), or paste them back to Claude:

GCP_PROJECT_ID=$PROJECT_ID
GCP_REGION=$REGION
GCP_WIF_PROVIDER=$WIF
GCP_DEPLOYER_SA=$DEPLOYER_SA
GCP_RUNTIME_SA=$RUNTIME_SA
API_PUBLIC=false

API_PUBLIC=false deploys the API so that only authenticated Google identities can call it.
Set it to true when the data may be public on the internet.
OUT
