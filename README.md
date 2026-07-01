# EcoTrack — Smart Waste Management Platform

EcoTrack is a modern SaaS platform that connects households and businesses with verified waste collectors. Built with a dual-backend architecture (Node.js/Express legacy + Python/FastAPI migration) and a Next.js 15 frontend, it provides real-time tracking, digital payments, reward incentives, AI-powered waste validation, and PWA support.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         Frontend (Next.js 15)                           │
│  Tailwind CSS · Leaflet Maps · PWA · ChatBot · react-leaflet           │
└─────────────────────────┬───────────────────────────────────────────────┘
                          │  HTTP / WebSocket
          ┌───────────────┴───────────────┐
          ▼                               ▼
┌──────────────────┐          ┌────────────────────────────┐
│  Node.js/Express  │          │  Python / FastAPI           │
│  (legacy, wip)    │          │  SQLAlchemy 2.0 async       │
│  Prisma ORM       │          │  PostgreSQL + PostGIS       │
│  Socket.IO        │          │  AI fraud detection         │
│  Paystack/Flw     │          │  ST_ClusterDBSCAN hotspots  │
└────────┬─────────┘          └──────────────┬───────────────┘
         │                                   │
         └───────────────┬───────────────────┘
                         ▼
              ┌──────────────────────┐
              │   PostgreSQL 16      │
              │   + PostGIS 3.4      │
              └──────────────────────┘
```

The project is mid-migration from a monolithic Node.js/Express backend (Prisma ORM, Socket.IO) to a Clean Architecture Python/FastAPI backend (SQLAlchemy 2.0 async, PostgreSQL/PostGIS). Frontend calls use a typed `api.*` client with auto Bearer token injection.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Frontend** | Next.js 15 (App Router), TypeScript, React 18, Tailwind CSS 3 |
| **Frontend Maps** | Leaflet + react-leaflet 4 (OpenStreetMap tiles, no API key) |
| **Frontend PWA** | Service worker, install prompt, push notifications |
| **New Backend** | Python 3.11+, FastAPI, SQLAlchemy 2.0 AsyncEngine, asyncpg |
| **New Database** | PostgreSQL 16 + PostGIS 3.4 (geospatial queries, ST_ClusterDBSCAN) |
| **Legacy Backend** | Node.js, Express.js, Prisma 5, Socket.IO |
| **Legacy Database** | PostgreSQL (via Prisma) or SQLite for local dev |
| **Auth** | JWT (Bearer token), bcrypt |
| **Payments** | Paystack, Flutterwave |
| **AI** | Fraud detection on waste reports (BackgroundTask) |
| **Real-time** | Socket.IO (legacy tracking) |

## Features

### User
- **Schedule Pickup** — Request waste collection with waste type, weight, and location
- **Real-time Tracking** — Track collector GPS location during pickup
- **Digital Payments** — Pay via card, bank transfer, USSD, or wallet balance
- **Digital Wallet** — In-app wallet with top-up and transaction history
- **Waste Reporting** — Submit waste reports with GPS coordinates and photos; AI-validated with 202 Accepted polling
- **Rewards & Referrals** — Earn Green Points, redeem for airtime, data, electricity, wallet credit, or discount codes
- **Notifications** — Push and in-app alerts for pickup status changes

### Collector
- **Job Management** — Accept/reject pickup assignments
- **Navigation** — Route guidance to pickup locations
- **Earnings Dashboard** — Daily and monthly earnings with history

### Admin
- **Dashboard** — Platform-wide stats (users, pickups, revenue)
- **User Management** — View, filter by role, toggle active status
- **Pickup Management** — View all pickups, filter by status
- **Hotspot Map** — Geospatial clustering (ST_ClusterDBSCAN) with density legend and EPS/min-points controls
- **Analytics** — Revenue, pickup volumes, waste type distribution, status distribution
- **CMS** — Create, edit, delete, publish static pages (About, Privacy, Terms, FAQ, Blog, Custom)
- **Site Settings** — Manage general, SEO, logo/branding, contact info, social media
- **Notifications** — Send push notifications to users

### AI Chatbot
- 24/7 conversational support with voice input/output (SpeechRecognition + SpeechSynthesis)
- Contextual quick-reply suggestions
- Session management
- Nigerian English (en-NG) language support

### PWA
- Install prompt with smart banner
- Offline asset caching via service worker
- Home screen icon with EcoTrack branding
- Push notification support

## Getting Started

### Prerequisites

- Node.js 18+
- Python 3.11+
- PostgreSQL 16 with PostGIS extension
- npm or yarn

### Environment Setup

```bash
git clone <repo-url>
cd ecotrack
cp backend/.env.example backend/.env
```

**`backend/.env`** key variables:

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | PostgreSQL DSN (e.g. `postgresql://user:pass@host:5432/ecotrack`) |
| `JWT_SECRET` | Secret key for signing JWTs |
| `PAYSTACK_SECRET_KEY` | Paystack live/test secret key |
| `FLUTTERWAVE_SECRET_KEY` | Flutterwave live/test secret key |
| `SMTP_*` | Email server for notifications |

**`frontend/.env.local`**:

```
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_SOCKET_URL=http://localhost:5000
```

### Backend (Python/FastAPI — primary)

```bash
cd backend
pip install -r requirements.txt
uvicorn src.main:app --reload --port 8000
```

API docs at `http://localhost:8000/docs`.

### Backend (Node.js/Express — legacy)

```bash
cd backend
npm install
npx prisma generate
npx prisma migrate dev
npm run dev
```

Legacy API on port 5000.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend at `http://localhost:3000`.

### Seed Data

```bash
cd backend
node seed.js
```

## Project Structure

```
ecotrack/
├── backend/
│   ├── src/                          # Python/FastAPI (primary)
│   │   ├── main.py                   # FastAPI app, CORS, lifespan
│   │   ├── config.py                 # Pydantic BaseSettings
│   │   ├── database.py               # AsyncEngine, AsyncSessionLocal
│   │   ├── api/
│   │   │   ├── deps.py               # get_current_user / get_optional_user
│   │   │   └── v1/
│   │   │       ├── __init__.py       # Router aggregation
│   │   │       ├── reports.py        # POST /reports, GET /reports/hotspots
│   │   │       └── endpoints/
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── domain.py             # User, Wallet, WalletTransaction, WasteReport
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   └── report.py             # Pydantic models
│   │   ├── services/
│   │   │   └── __init__.py
│   │   ├── core/
│   │   │   └── __init__.py
│   │   └── workers/
│   │       └── __init__.py
│   ├── src/ (Node)                   # TypeScript/Express (legacy)
│   │   ├── server.ts
│   │   ├── controllers/
│   │   ├── middleware/               # Auth, rate limiting, security
│   │   ├── routes/
│   │   ├── services/
│   │   └── utils/
│   ├── prisma/
│   │   └── schema.prisma
│   ├── seed.js
│   ├── .env
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── layout.tsx            # Root: AuthProvider, PWA, ChatBot
│   │   │   ├── page.tsx              # Landing page
│   │   │   ├── auth/
│   │   │   │   ├── login/page.tsx
│   │   │   │   ├── register/page.tsx
│   │   │   │   └── forgot-password/page.tsx
│   │   │   ├── user/
│   │   │   │   ├── layout.tsx        # User sidebar + topbar
│   │   │   │   ├── dashboard/page.tsx
│   │   │   │   ├── pickups/page.tsx
│   │   │   │   ├── pickup/new/page.tsx
│   │   │   │   ├── track/page.tsx
│   │   │   │   ├── payments/page.tsx
│   │   │   │   ├── report/page.tsx
│   │   │   │   └── rewards/page.tsx
│   │   │   ├── collector/
│   │   │   │   ├── layout.tsx        # Collector sidebar (useAuth guard)
│   │   │   │   └── dashboard/page.tsx
│   │   │   ├── admin/
│   │   │   │   ├── layout.tsx        # Admin sidebar (useAuth guard)
│   │   │   │   ├── dashboard/page.tsx
│   │   │   │   ├── users/page.tsx
│   │   │   │   ├── pickups/page.tsx
│   │   │   │   ├── hotspots/page.tsx
│   │   │   │   ├── analytics/page.tsx
│   │   │   │   ├── settings/page.tsx
│   │   │   │   ├── cms/page.tsx
│   │   │   │   ├── cms/new/page.tsx
│   │   │   │   └── cms/edit/[id]/page.tsx
│   │   │   ├── about/page.tsx
│   │   │   ├── contact/page.tsx
│   │   │   ├── faq/page.tsx
│   │   │   ├── privacy/page.tsx
│   │   │   └── terms/page.tsx
│   │   ├── components/
│   │   │   ├── PublicHeader.tsx
│   │   │   ├── PublicFooter.tsx
│   │   │   ├── MailingListSlider.tsx
│   │   │   ├── chat/
│   │   │   │   └── ChatBot.tsx
│   │   │   ├── map/
│   │   │   │   └── ClusterMap.tsx
│   │   │   └── pwa/
│   │   │       ├── PWAProvider.tsx
│   │   │       └── InstallPrompt.tsx
│   │   ├── lib/
│   │   │   ├── api/client.ts         # Typed HTTP client with auth
│   │   │   ├── context/AuthContext.tsx
│   │   │   ├── cms.ts                # CMS page fetcher (ISR)
│   │   │   └── hooks/
│   │   │       ├── useGeolocation.ts
│   │   │       └── usePoll202.ts
│   │   └── styles/
│   │       └── globals.css
│   ├── .env.local
│   ├── next.config.js
│   ├── tailwind.config.js
│   └── tsconfig.json
├── vercel_deployment_guide.md
├── start-backend.bat / .ps1
└── start-frontend.bat / .ps1
```

## API Endpoints

### FastAPI (primary) — `/api/v1/`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/auth/register` | No | Register new user |
| POST | `/auth/login` | No | Login, returns JWT |
| GET | `/auth/me` | Yes | Current user profile |
| POST | `/auth/forgot-password` | No | Send password reset email |
| POST | `/reports` | No | Submit waste report (returns 202) |
| GET | `/reports/hotspots` | No | Geospatial cluster data (GeoJSON) |
| GET | `/pickups` | Yes | User's pickup requests |
| POST | `/pickups` | Yes | Create pickup request |
| GET | `/payments/wallet` | Yes | Wallet balance |
| GET | `/payments/history` | Yes | Transaction history |
| GET | `/rewards` | Yes | Green Points balance |
| POST | `/rewards/redeem` | Yes | Redeem points for reward |
| GET | `/dashboard` | Yes | User dashboard stats |
| GET | `/collector/stats` | Collector | Collector dashboard stats |
| GET | `/tracking/:id` | Yes | Collector GPS location by pickup ID |
| GET | `/admin/stats` | Admin | Platform statistics |
| GET | `/admin/users` | Admin | List all users |
| PUT | `/admin/users/:id` | Admin | Update user (toggle active) |
| GET | `/admin/pickups` | Admin | All pickup requests |
| GET | `/admin/revenue` | Admin | Revenue analytics |
| GET | `/cms` | Yes | List CMS pages |
| POST | `/cms` | Admin | Create CMS page |
| GET | `/cms/:id` | No | Get CMS page by ID |
| PUT | `/cms/:id` | Admin | Update CMS page |
| DELETE | `/cms/:id` | Admin | Delete CMS page |
| GET | `/cms/slug/:slug` | No | Get CMS page by slug (ISR) |
| GET | `/settings` | No | Get site settings |
| PUT | `/settings` | Admin | Update site settings |
| POST | `/chatbot/start` | No | Start chatbot session |
| POST | `/chatbot/message` | No | Send chatbot message |
| POST | `/newsletter/subscribe` | No | Mailing list subscription |
| GET | `/public/stats` | No | Public landing page statistics |

### Node/Express (legacy) — `/api/`

Legacy endpoints maintained during migration for Socket.IO and payment callbacks.

## Frontend Routes

| Route | Role | Description |
|-------|------|-------------|
| `/` | Public | Landing page |
| `/auth/login` | Public | Login |
| `/auth/register` | Public | Register |
| `/auth/forgot-password` | Public | Password reset |
| `/about` | Public | About Us |
| `/contact` | Public | Contact |
| `/faq` | Public | FAQ |
| `/privacy` | Public | Privacy Policy |
| `/terms` | Public | Terms of Service |
| `/user/dashboard` | USER | User overview with stats, recent pickups, quick actions |
| `/user/pickups` | USER | Pickup history with status filter |
| `/user/pickup/new` | USER | Schedule a pickup |
| `/user/track` | USER | Real-time collector tracking |
| `/user/payments` | USER | Wallet & payment history |
| `/user/report` | USER | Waste report (camera + GPS, 202 polling) |
| `/user/rewards` | USER | Green Points & redemptions |
| `/collector/dashboard` | COLLECTOR | Collector job management & earnings |
| `/admin/dashboard` | ADMIN | Platform stats |
| `/admin/users` | ADMIN | Manage users |
| `/admin/pickups` | ADMIN | Manage pickups |
| `/admin/hotspots` | ADMIN | Waste hotspot map |
| `/admin/analytics` | ADMIN | Revenue & pickup analytics |
| `/admin/settings` | ADMIN | Site configuration |
| `/admin/cms` | ADMIN | CMS page management |

## Auth Flow

```
Register ──► POST /auth/register ──► JWT token + user object
                                              │
Login ──► POST /auth/login ──► JWT token + user object
                                       │
                              ┌────────┴────────┐
                              ▼                  ▼
                      AuthContext            localStorage
                      (React state)         (token, user)
                              │
                              ▼
                     api.* client (get/post/put/del)
                     (auto-injects Bearer header)
```

The `api.*` client automatically reads the token from localStorage. Public endpoints use `{ skipAuth: true }`.

## Waste Report Flow (202 Accepted)

```
User submits report ──► POST /api/v1/reports
                              │
                              ▼
                    202 Accepted ──► { id, status: "PENDING" }
                              │
                    ┌─────────┴─────────┐
                    ▼                   ▼
              BackgroundTask       Frontend polls
           (AI fraud check)     GET /reports/:id
                    │            (exponential backoff
                    ▼             1s → 30s, 15 retries)
           status: VERIFIED
           or FRAUDULENT
```

## Hotspot Map

The admin hotspots page uses PostgreSQL PostGIS `ST_ClusterDBSCAN` with configurable epsilon (distance tolerance) and minimum-points parameters. Clusters are returned as GeoJSON via `ST_Union` + `ST_AsGeoJSON` and rendered on a Leaflet map with OpenStreetMap tiles. Cluster color intensity scales by report count.

## Deployment

| Component | Platform | Notes |
|-----------|----------|-------|
| Frontend | Vercel | Next.js 15, zero-config |
| Backend (FastAPI) | Render / Railway | Persistent HTTP server |
| Backend (Node) | Render / Railway | Persistent for Socket.IO |
| Database | Supabase / Neon | PostgreSQL 16 with PostGIS |

### Frontend Build

```bash
cd frontend
npm run build
```

### Backend Build (Python)

```bash
cd backend
pip install -r requirements.txt
uvicorn src.main:app --host 0.0.0.0 --port 8000
```

### Backend Build (Node)

```bash
cd backend
npm install && npx prisma generate && npx prisma migrate deploy && npm run build
npm start
```

## License

MIT

## Authors

EcoTrack Team
