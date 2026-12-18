# NoteBridge Azure Deployment Guide

This guide walks you through deploying NoteBridge to **Azure App Service** with **PostgreSQL Flexible Server** and **Azure Blob Storage**.

---

## 📋 Prerequisites

- Azure subscription
- GitHub repository with this codebase
- Azure CLI installed (optional, for verification)

---

## 🏗️ Step 1: Create Azure Resources via Portal

### 1.1 Create Resource Group

1. Go to [Azure Portal](https://portal.azure.com)
2. Search **"Resource groups"** → **+ Create**
3. Fill in:
   - **Subscription**: Your subscription
   - **Resource group**: `notebridge-rg` (or your preferred name)
   - **Region**: Choose closest to your users (e.g., `East US`, `West Europe`)
4. **Review + create** → **Create**

---

### 1.2 Create Azure PostgreSQL Flexible Server

1. Search **"Azure Database for PostgreSQL flexible servers"** → **+ Create**
2. **Basics tab**:
   - **Resource group**: `notebridge-rg`
   - **Server name**: `notebridge-db` (must be globally unique)
   - **Region**: Same as resource group
   - **PostgreSQL version**: `16` (or latest)
   - **Workload type**: `Development` (or `Production` for prod)
   - **High availability**: `Zone redundant` (prod) / `None` (dev)
3. **Compute + storage**:
   - **Compute tier**: `Burstable` (dev) / `General Purpose` (prod)
   - **Instance**: `Standard_B1ms` (1 vCore, 2 GiB) — adjust for load
   - **Storage**: `32 GiB` minimum, auto-growth enabled
4. **Networking tab**:
   - **Connectivity method**: `Public access (allowed IP addresses)`
   - **Firewall rules**: Add `0.0.0.0 - 255.255.255.255` for Azure services
   - ✅ **Allow public access from Azure services and resources within Azure to this server**
5. **Tags tab** (optional): Add `Environment=production`, `App=notebridge`
6. **Review + create** → **Create** (takes 5-10 min)

**After creation, note down:**
- **Server name**: `notebridge-db.postgres.database.azure.com`
- **Admin username**: `notebridge_admin` (or what you set)
- **Admin password**: (what you set)

**Create database:**
1. Go to the PostgreSQL server → **Databases** → **+ Add database**
2. Name: `notebridge`
3. **Save**

**Configure SSL (required):**
1. Go to **Server parameters**
2. Search `ssl` → ensure `ssl = on` (default)
3. Connection string must include `?sslmode=require`

---

### 1.3 Create Azure Storage Account (Blob Storage)

1. Search **"Storage accounts"** → **+ Create**
2. **Basics tab**:
   - **Resource group**: `notebridge-rg`
   - **Storage account name**: `notebridgestorage` (globally unique, lowercase, 3-24 chars)
   - **Region**: Same as resource group
   - **Performance**: `Standard`
   - **Redundancy**: `LRS` (dev) / `ZRS` or `GRS` (prod)
3. **Advanced tab**:
   - ✅ **Allow blob public access** → **Disabled** (secure)
   - ✅ **Enable secure transfer** → **Enabled**
   - **Minimum TLS version**: `1.2`
4. **Review + create** → **Create**

**Create container:**
1. Go to Storage account → **Data storage** → **Containers** → **+ Container**
2. Name: `documents`
3. **Anonymous access level**: `Private (no anonymous access)`
4. **Create**

**Get connection string:**
1. Go to **Security + networking** → **Access keys**
2. Copy **Connection string** (Key 1 or Key 2)

---

### 1.4 Create Azure App Service (Web App)

1. Search **"App Services"** → **+ Create** → **Web App**
2. **Basics tab**:
   - **Resource group**: `notebridge-rg`
   - **Name**: `notebridge-app` (globally unique, becomes `notebridge-app.azurewebsites.net`)
   - **Publish**: `Code`
   - **Runtime stack**: `Python 3.11`
   - **Operating System**: `Linux`
   - **Region**: Same as resource group
   - **Pricing tier**: `Basic B1` (dev) / `Standard S1+` (prod)
3. **Deployment tab**:
   - **Continuous deployment**: **Disable** (we'll use GitHub Actions)
4. **Networking tab**:
   - **Public access**: `On`
5. **Monitoring tab**:
   - **Application Insights**: **Enable** (optional but recommended)
6. **Tags tab**: Add `Environment=production`, `App=notebridge`
7. **Review + create** → **Create**

**After creation, configure startup command:**
1. Go to App Service → **Settings** → **Configuration** → **General settings**
2. **Startup command**: `gunicorn --bind=0.0.0.0 --workers=4 --timeout=120 wsgi:app`
3. **Save**

---

## 🔐 Step 2: Configure Environment Variables in App Service

Go to **App Service** → **Settings** → **Environment variables** → **Add** each:

| Name | Value | Notes |
|------|-------|-------|
| `FLASK_ENV` | `production` | Required |
| `SECRET_KEY` | `your-64-char-hex-key` | Generate: `python -c "import secrets; print(secrets.token_hex(32))"` |
| `DATABASE_URL` | `postgresql://notebridge_admin:YourPassword@notebridge-db.postgres.database.azure.com:5432/notebridge?sslmode=require` | Use your actual credentials |
| `STORAGE_MODE` | `azure` | Required for Blob Storage |
| `AZURE_STORAGE_CONNECTION_STRING` | `DefaultEndpointsProtocol=https;AccountName=notebridgestorage;AccountKey=...;EndpointSuffix=core.windows.net` | From Storage Account → Access keys |
| `AZURE_STORAGE_CONTAINER` | `documents` | Must match container name |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | *(optional)* | If using App Insights |

**⚠️ Important:**
- Never commit real secrets to git
- Use GitHub Actions secrets for CI/CD (see below)
- Restart App Service after adding env vars

---

## 🔄 Step 3: Configure GitHub Actions CI/CD

### 3.1 Add GitHub Repository Secrets

Go to your GitHub repo → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**

| Secret Name | Value |
|-------------|-------|
| `AZURE_CREDENTIALS` | Output from `az ad sp create-for-rbac` (see below) |

**Create Azure Service Principal:**
```bash
# Run in Azure Cloud Shell or local Azure CLI
az ad sp create-for-rbac \
  --name "notebridge-github-actions" \
  --role contributor \
  --scopes /subscriptions/<SUBSCRIPTION_ID>/resourceGroups/notebridge-rg \
  --sdk-auth
```

Copy the **entire JSON output** → paste as `AZURE_CREDENTIALS` secret.

### 3.2 Update Workflow File

Edit `.github/workflows/azure-deploy.yml` and change:
```yaml
env:
  AZURE_WEBAPP_NAME: notebridge-app      # Your App Service name
  AZURE_RESOURCE_GROUP: notebridge-rg    # Your Resource Group name
```

### 3.3 Trigger Deployment

Push to `main` branch or run workflow manually from **Actions** tab.

---

## 🗄️ Step 4: Run Database Migrations

After first deployment, run migrations:

### Option A: Azure Cloud Shell (recommended)

```bash
# In Azure Portal → Cloud Shell (bash)
cd /home/<user>
git clone https://github.com/<your-username>/notebridge.git
cd notebridge

# Set env vars (same as App Service)
export FLASK_ENV=production
export DATABASE_URL="postgresql://..."
export SECRET_KEY="..."
export STORAGE_MODE=azure
export AZURE_STORAGE_CONNECTION_STRING="..."
export AZURE_STORAGE_CONTAINER=documents

# Run migrations
python -m flask db upgrade
```

### Option B: SSH into App Service

1. App Service → **Development Tools** → **SSH**
2. Run:
```bash
cd /home/site/wwwroot
python -m flask db upgrade
```

---

## ✅ Step 5: Verify Deployment

1. Visit `https://notebridge-app.azurewebsites.net`
2. Test:
   - ✅ Register new user
   - ✅ Login
   - ✅ Create subject
   - ✅ Upload document (PDF/DOCX/TXT)
   - ✅ View document
   - ✅ Download document
   - ✅ Search
   - ✅ Generate summary

---

## 🔧 Troubleshooting

### App won't start / 500 errors
- Check **Log stream** in App Service
- Verify all environment variables are set
- Check `SECRET_KEY` is 64 hex chars
- Verify `DATABASE_URL` format with `?sslmode=require`

### Database connection fails
- Confirm PostgreSQL firewall allows Azure services
- Verify connection string credentials
- Check SSL mode is `require`

### File upload fails
- Verify `AZURE_STORAGE_CONNECTION_STRING` is correct
- Confirm container `documents` exists
- Check storage account allows public network access (or configure VNet)

### GitHub Actions fails
- Verify `AZURE_CREDENTIALS` secret is valid JSON
- Check service principal has Contributor role on resource group
- Ensure workflow file has correct app/resource group names

---

## 💰 Cost Optimization (Dev)

| Resource | Dev Tier | Est. Monthly |
|----------|----------|--------------|
| App Service | Basic B1 | ~$13 |
| PostgreSQL | Burstable B1ms | ~$15 |
| Storage | LRS 32GB | ~$2 |
| **Total** | | **~$30/mo** |

For production, upgrade to:
- App Service: Standard S1+ (~$75+)
- PostgreSQL: General Purpose (~$100+)
- Storage: ZRS/GRS

---

## 📝 Summary of Created Files

| File | Purpose |
|------|---------|
| `wsgi.py` | Gunicorn entry point for production |
| `.github/workflows/azure-deploy.yml` | CI/CD pipeline |
| `.env.production.example` | Reference for production env vars |
| `AZURE_DEPLOYMENT_GUIDE.md` | This guide |

---

## 🔗 Useful Links

- [Azure App Service Python docs](https://learn.microsoft.com/azure/app-service/quickstart-python)
- [PostgreSQL Flexible Server docs](https://learn.microsoft.com/azure/postgresql/flexible-server/)
- [Azure Blob Storage Python SDK](https://learn.microsoft.com/azure/storage/blobs/storage-quickstart-blobs-python)
- [GitHub Actions for Azure](https://github.com/Azure/actions-workflow-samples)