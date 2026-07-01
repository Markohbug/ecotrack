# EcoTrack Production Deployment Guide

Deploying a complex stack (Next.js Frontend + Python/FastAPI + python-socketio) requires a split-architecture approach.

> [!WARNING]
> **Why we can't deploy the Backend to Vercel:**
> Vercel is a Serverless environment. It terminates connections the exact millisecond an API request closes. Because EcoTrack uses **python-socketio** for real-time waste collector tracking, deploying the backend to Vercel will instantly kill your WebSockets and map tracking.

To achieve enterprise-grade stability, we use a **Hybrid Deployment Strategy**:
* **Frontend:** Vercel (Unmatched speed, edge rendering, and Next.js optimization)
* **Backend:** Render or Railway (Persistent server instances needed for WebSockets)
* **Database:** Supabase or Neon (Serverless PostgreSQL with PostGIS extension)

---

## Phase 1: Preparation

1. **Commit your Codebase**
   Make sure all your EcoTrack code is committed and pushed into a single GitHub repository.
   ```bash
   git init
   git add .
   git commit -m "Production release"
   git branch -M main
   git push -u origin main
   ```

2. **Provision a PostgreSQL Database with PostGIS**
   * Go to [Supabase](https://supabase.com/) or [Neon.tech](https://neon.tech/).
   * Create a new Database project.
   * **Enable the PostGIS extension** (required for waste-report geospatial queries and hotspot clustering):
     - **Supabase**: Go to Database > Extensions, search for `postgis` and enable it.
     - **Neon**: Run `CREATE EXTENSION IF NOT EXISTS postgis;` in the SQL editor.
   * Copy the strict PostgreSQL connection URI. It will look like:
     `postgresql://user:password@hostname.com:5432/db_name?sslmode=require`

3. **Configure Python Environment**
   * Ensure Python 3.11+ is available.
   * Install dependencies locally to verify:
     ```bash
     cd backend
     pip install -r requirements.txt
     ```

---

## Phase 2: Deploy the Backend (The Engine)

Since the backend runs persistent WebSockets (python-socketio) and requires a long-lived process, we recommend [Render.com](https://render.com) or [Railway.app](https://railway.app):

1. **Create a Web Service**: Connect your GitHub account and select your EcoTrack repository.
2. **Set the Root Directory**: In the setup screen, type `backend` as your root directory.
3. **Set Runtime**: Select **Python 3.11+** (Render auto-detects from `requirements.txt`; on Railway, set the runtime explicitly).
4. **Configure Build & Start**:

   | Field | Value |
   |-------|-------|
   | **Build Command** | `pip install -r requirements.txt && alembic upgrade head` |
   | **Start Command** | `uvicorn src.main:app --host 0.0.0.0 --port 5000` |

5. **Environment Variables**: Open your Dashboard Settings and inject:

   | Variable | Description | Required |
   |----------|-------------|----------|
   | `DATABASE_URL` | Your live PostgreSQL DSN (with async driver) | **Yes** |
   | `JWT_SECRET` | A long random string for auth security | **Yes** |
   | `JWT_ALGORITHM` | JWT signing algorithm (default `HS256`) | **Yes** |
   | `CORS_ORIGINS` | Comma-separated allowed origins, e.g. `https://your-app.vercel.app` | **Yes** |
   | `ENVIRONMENT` | Set to `production` | **Yes** |
   | `REDIS_URL` | Redis connection string (optional, for production token blacklist + caching) | Optional |
   | `PAYSTACK_SECRET_KEY` | Paystack live secret key | If using payments |
   | `PAYSTACK_PUBLIC_KEY` | Paystack live public key | If using payments |
   | `FLUTTERWAVE_SECRET_KEY` | Flutterwave live secret key | If using payments |
   | `GOOGLE_MAPS_API_KEY` | Google Maps Directions API key | If using route guidance |
   | `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASS` / `SMTP_FROM` | SMTP server for password reset / welcome emails | Optional |
   | `FIREBASE_PROJECT_ID` / `FIREBASE_CLIENT_EMAIL` / `FIREBASE_PRIVATE_KEY` | Firebase Cloud Messaging credentials | If using push notifications |

6. **Review Health Check**: After deployment, verify the API is live:
   ```bash
   curl https://your-app.onrender.com/health
   ```
   Expected response: `{"status":"ok","service":"EcoTrack API","version":"1.0.0"}`

7. **Verify API docs**: Open `https://your-app.onrender.com/docs` — you should see the auto-generated Swagger UI with all endpoints.

---

## Phase 3: Deploy the Frontend (Vercel)

Now that your EcoTrack Backend is live, bind the Next.js frontend via Vercel.

1. **Import Project**: Log into [Vercel](https://vercel.com) and click **Add New Project**.
2. **Select Repository**: Pick your GitHub EcoTrack repository.
3. **Configure Project Settings**:
   * **Framework Preset**: Next.js (Vercel auto-detects this).
   * **Root Directory**: Click the edit button and select the `frontend` folder. *(Crucial step!)*
4. **Add Environment Variables**:

   | Variable | Value |
   |----------|-------|
   | `NEXT_PUBLIC_API_URL` | `https://your-app.onrender.com` (the live backend URL from Phase 2) |
   | `NEXT_PUBLIC_SOCKET_URL` | `https://your-app.onrender.com` (same URL for Socket.IO) |

5. **Hit Deploy!**
   Vercel will compile Tailwind, run the Next.js production builds, and allocate it to a live worldwide edge-network.

> [!SUCCESS]
> **Congratulations!**
> Your backend is securely running on a persistent Python/FastAPI server with PostgreSQL + PostGIS on Render, and your Next.js frontend is served on Vercel at lightning-fast speeds.

---

## Phase 4: Post-Deployment Checklist

- [ ] Run `alembic upgrade head` (included in the build command — verify no errors)
- [ ] Test `GET /health` returns `200 OK`
- [ ] Register a test user via `POST /api/v1/auth/register`
- [ ] Log in via `POST /api/v1/auth/login` and confirm a JWT is returned
- [ ] Verify the frontend loads and shows live stats (from `GET /api/v1/public/stats`)
- [ ] Test wallet top-up and pickup creation flow
- [ ] Verify WebSocket tracking connects (`/api/v1/tracking/by-pickup/{id}`)
- [ ] Set up custom domain (optional but recommended)
- [ ] Configure Sentry monitoring for error tracking

---

## Troubleshooting

| Symptom | Likely Cause | Fix |
|---------|-------------|-----|
| Frontend shows 0 for all stats | `GET /api/v1/public/stats` failing | Check `DATABASE_URL` and that tables exist |
| `alembic upgrade head` fails | PostGIS extension not enabled | Run `CREATE EXTENSION IF NOT EXISTS postgis;` on the database |
| WebSocket tracking not working | python-socketio behind proxy issues | Enable WebSocket support in Render/Railway dashboard settings |
| File uploads broken | Missing `UPLOAD_DIR` or disk space | Set `UPLOAD_DIR` to a persistent volume path, or migrate to S3/Cloudinary |
| CORS errors in browser | `CORS_ORIGINS` doesn't include Vercel domain | Update `CORS_ORIGINS` to include `https://your-app.vercel.app` |
| Payment webhooks failing | Paystack can't reach backend | Ensure webhook endpoint is publicly accessible; use ngrok for testing |
