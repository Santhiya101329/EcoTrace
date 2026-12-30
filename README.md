 <div align="center">

# 🌿 EcoTrace

### Smart E-Waste Collection & Recycling Platform

**Making E-Waste Collection Smarter, Safer and More Traceable.**

A full-stack platform connecting Customers, Collectors, Recyclers and Administrators through a centralized e-waste management ecosystem.

<br/>

[![Live Website](https://img.shields.io/badge/🌐_Live_Website-Visit-2ea44f?style=for-the-badge)](https://eco-trace-alpha.vercel.app)
[![GitHub](https://img.shields.io/badge/GitHub-Repository-181717?style=for-the-badge&logo=github)](https://github.com/Santhiya101329/EcoTrace)
[![API Docs](https://img.shields.io/badge/API-Documentation-009688?style=for-the-badge&logo=fastapi)](https://ecotrace-api-0ldm.onrender.com/docs)

<br/>

![React](https://img.shields.io/badge/React-20232A?style=flat-square&logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-007ACC?style=flat-square&logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-646CFF?style=flat-square&logo=vite&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![Supabase](https://img.shields.io/badge/Supabase-3ECF8E?style=flat-square&logo=supabase&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=flat-square&logo=postgresql&logoColor=white)
![Vercel](https://img.shields.io/badge/Vercel-000000?style=flat-square&logo=vercel&logoColor=white)
![Render](https://img.shields.io/badge/Render-46E3B7?style=flat-square&logo=render&logoColor=white)

</div>

---

## 📌 Overview

EcoTrace is a full-stack e-waste collection and recycling management platform designed to simplify the collection, tracking, verification and management of electronic waste.

It provides dedicated dashboards for four different roles, enabling a coordinated workflow from customer pickup requests to collection verification and recycling documentation.

By combining modern web technologies, GPS-based verification, AI-powered assistance and secure digital record management, EcoTrace aims to make e-waste management more transparent, organized and accessible.

## 🎯 Problem Statement

Traditional e-waste collection processes face challenges such as:

- Lack of organized pickup coordination.
- Difficulty tracking collection requests.
- Limited visibility into collection activities.
- Challenges verifying pickup locations.
- Inadequate digital documentation of recycling activities.

## 💡 Our Solution

EcoTrace brings all stakeholders together through one centralized platform.

It enables customers to request pickups, administrators to coordinate operations, collectors to verify and complete collections, and recyclers to maintain recycling documentation.

## ✨ Key Features

### 👤 Customer Portal
- Secure registration and login.
- Submit electronic waste pickup requests.
- Provide pickup location and item information.
- Track pickup request progress.
- View notifications and environmental impact information.

### 🚚 Collector Portal
- View administrator-assigned pickup requests.
- Access customer and pickup location details.
- Capture pickup photo evidence.
- GPS-based pickup location verification.
- 150-metre geofence validation.
- Update collection status.
- Manage notifications.

### ♻️ Recycler Portal
- Dedicated recycler dashboard.
- View collected e-waste records.
- Manage recycling and processing activities.
- Upload recycling certificates and supporting documents.
- Maintain recycling documentation.

### 🛡️ Admin Portal
- Centralized administrative dashboard.
- Review and manage pickup requests.
- Assign collectors to requests.
- Approve collector accounts.
- Manage recycler records and access.
- Monitor collection activities.
- Manage platform operations and notifications.

### 🤖 AI-Powered Assistance
- Google Gemini API integration.
- AI-powered chatbot assistance.
- Environment-based API credential management.

### 📍 GPS-Based Verification
- Capture collector GPS coordinates.
- Compare collector and customer pickup locations.
- Calculate geographical distance using the Haversine formula.
- Apply a 150-metre pickup geofence.
- Maintain digital collection evidence.

### 🔔 Notification System
- Role-based notifications.
- Read and unread status management.
- Persistent notification status.
- Dynamic unread notification count.
- Notification-based navigation.

### 🔐 Security & Traceability
- JWT-based authentication.
- Role-based access control (RBAC).
- Protected backend API endpoints.
- Supabase database security policies.
- Private file storage and signed URLs.
- Backend validation.
- QR-based traceability support.
- Secure environment variable management.

---

## 🏗️ System Architecture

EcoTrace uses a layered full-stack architecture.

```text
                    ECO TRACE PLATFORM
                            |
          +-----------------+-----------------+
          |                 |                 |
       Customer          Collector          Recycler
          |                 |                 |
          +-----------------+-----------------+
                            |
                           Admin
                            |
                            v
                    REACT FRONTEND
                 React + TypeScript + Vite
                            |
                         REST API
                            |
                            v
                    FASTAPI BACKEND
                   Python + SQLAlchemy
                            |
                +-----------+-----------+
                |                       |
                v                       v
          SUPABASE DATABASE      SUPABASE STORAGE
             PostgreSQL             Private Files

                 External Integrations
                 • Google Gemini AI
                 • GPS Location Services
                 • QR Traceability

                    Deployment
                 • Vercel - Frontend
                 • Render - Backend
                 • GitHub - Source Code
```

### Architecture Diagram

Add the architecture image to your repository at:

`docs/EcoTrace_System_Architecture.png`

Then display it here:

![EcoTrace Architecture](docs/EcoTrace_System_Architecture.png)

## 🛠️ Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Styling | CSS, Responsive UI |
| Backend | Python, FastAPI |
| ORM | SQLAlchemy |
| Database | Supabase PostgreSQL |
| File Storage | Supabase Storage |
| Authentication | JWT |
| AI Integration | Google Gemini API |
| Communication | REST APIs |
| Frontend Hosting | Vercel |
| Backend Hosting | Render |
| Version Control | Git, GitHub |
| Backend Testing | Pytest |
| Frontend Testing | Vitest |

## 🔄 Application Workflow

```text
User Registration
       ↓
Customer Pickup Request
       ↓
Administrator Review
       ↓
Collector Assignment
       ↓
E-Waste Collection
       ↓
GPS Location Verification
       ↓
Collection Status Update
       ↓
Recycler Documentation
       ↓
Administrative Monitoring
```

## 🧪 Testing & Quality Assurance

Latest reported automated test results:

| Test | Result |
|---|---:|
| Backend Pytest | 18/18 Passed |
| Frontend Vitest | 25/25 Passed |
| TypeScript Check | Passed |
| Vite Production Build | Passed |
| Python Compile Check | Passed |

## 🚀 Live Deployment

| Component | Platform | Link |
|---|---|---|
| Frontend | Vercel | [Visit Website](https://eco-trace-alpha.vercel.app) |
| Backend | Render | [Backend URL](https://ecotrace-api-0ldm.onrender.com) |
| API Documentation | FastAPI Swagger | [Explore API](https://ecotrace-api-0ldm.onrender.com/docs) |
| Database | Supabase | PostgreSQL |

## ⚙️ Local Installation

### Prerequisites

- Node.js and npm
- Python 3.12+
- Git
- Supabase project credentials
- Google Gemini API key for AI functionality

### 1. Clone Repository

```bash
git clone https://github.com/Santhiya101329/EcoTrace.git
cd EcoTrace
```

### 2. Frontend Setup

```bash
npm install
```

Create a frontend `.env` file:

```env
VITE_API_BASE_URL=http://localhost:8000
```

Start the frontend:

```bash
npm run dev
```

### 3. Backend Setup

```bash
cd backend
python -m venv venv
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure the required backend environment variables in `backend/.env`, following the project's configuration.

Start the backend using the configured FastAPI application entry point.

API documentation:

```text
http://localhost:8000/docs
```

> ⚠️ Never commit `.env` files, passwords, API keys, service-role keys or database credentials to GitHub.

## 🌱 Future Enhancements

- Advanced e-waste analytics and reporting.
- Collection route optimization.
- Expanded recycling impact analytics.
- Enhanced notification monitoring.
- Additional sustainability insights.

## 🎯 Project Objective

To develop a structured, transparent and technology-driven ecosystem that improves electronic waste collection, verification, tracking and recycling management.

## 👩‍💻 Developer

**Individual Full-Stack Development Project**

Developed using modern frontend, backend, database and cloud technologies.

[![GitHub](https://img.shields.io/badge/GitHub-Santhiya101329-181717?style=for-the-badge&logo=github)](https://github.com/Santhiya101329)

---

<div align="center">

### 🌿 EcoTrace — Track Waste. Transform Tomorrow.

**Building a smarter path towards sustainable e-waste management.**

</div>
