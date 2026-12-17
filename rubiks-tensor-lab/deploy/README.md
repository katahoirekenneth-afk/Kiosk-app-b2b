# Deploying the data API to Google Cloud Run

The API in `api/` runs as one container (the `Dockerfile` at the root). It is read-only: all data is
baked into the image at build time and validated there, so there is no database to run and nothing to back up.

## What it costs

Cloud Run bills per request-second and scales to zero (`--min-instances 0`), so an idle API costs nothing.
The free tier covers 2 million requests and 180,000 vCPU-seconds a month. Artifact Registry keeps the
images (0.5 GB free; each image is about 70 MB). Billing must be enabled on the project all the same.

## One-time setup (about 5 minutes, done by the project owner)

1. Open Google Cloud Shell: https://shell.cloud.google.com
2. Create a project, or pick one, and link a billing account to it.
3. Run the setup script from this repository:

   ```bash
   git clone https://github.com/katahoirekenneth-afk/website-rubiks && cd website-rubiks
   bash deploy/gcp-setup.sh YOUR_PROJECT_ID africa-south1
   ```

   `africa-south1` (Johannesburg) is the Cloud Run region nearest Kampala; `europe-west1` is cheaper (tier 1 pricing).
   The script enables the APIs, creates an image repository, two service accounts
   (a deployer with only deploy rights, and a runtime account with no rights at all) and a
   Workload Identity pool that trusts **only the `main` branch of this repository**. No key file is created.

4. In GitHub: Settings > Secrets and variables > Actions > **Variables**, add the six values the script printed:
   `GCP_PROJECT_ID`, `GCP_REGION`, `GCP_WIF_PROVIDER`, `GCP_DEPLOYER_SA`, `GCP_RUNTIME_SA`, `API_PUBLIC`.
   They are identifiers, not secrets.

## Deploy

Actions > **Deploy API to Cloud Run** > Run workflow (branch `main`). The workflow validates the data, runs the
tests, builds the image, pushes it, deploys the service `tensorlab-api` and writes the service URL to the run summary.
The first deploy creates a GitHub environment named `production`; add required reviewers to it if deploys should need approval.

## Public or private

`API_PUBLIC=false` (the default the script prints) deploys a private service: only Google identities with
`roles/run.invoker` can call it, for example `curl -H "Authorization: Bearer $(gcloud auth print-identity-token)" URL/v1/health`.
Set `API_PUBLIC=true` and deploy again to let anyone on the internet query it, which the website needs to call it from the browser.

## Without GitHub Actions

From Cloud Shell, in the repository:

```bash
gcloud run deploy tensorlab-api --source . --region africa-south1 --port 8080 --no-allow-unauthenticated
```

## Rolling back

`gcloud run services update-traffic tensorlab-api --region REGION --to-revisions REVISION=100`
(`gcloud run revisions list --service tensorlab-api --region REGION` lists them).
