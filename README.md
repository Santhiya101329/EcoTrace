<div align="center">

# 🌿 EcoTrace

### Smart E-Waste Collection & Recycling Platform

**Making E-Waste Collection Smarter, Safer and More Traceable.**

A full-stack web application that connects **Customers**, **Collectors**, **Recyclers** and **Administrators** through a centralized e-waste collection and management system.

<br/>

[![Live Website](https://img.shields.io/badge/🌐_Live_Website-Visit-2ea44f?style=for-the-badge)](https://eco-trace-alpha.vercel.app)

<br/>

![React](https://img.shields.io/badge/React-20232A?style=flat-square&logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-007ACC?style=flat-square&logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-646CFF?style=flat-square&logo=vite&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=flat-square&logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![Supabase](https://img.shields.io/badge/Supabase-3ECF8E?style=flat-square&logo=supabase&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=flat-square&logo=postgresql&logoColor=white)
![JWT](https://img.shields.io/badge/JWT-Auth-000000?style=flat-square&logo=jsonwebtokens&logoColor=white)
![Vercel](https://img.shields.io/badge/Vercel-000000?style=flat-square&logo=vercel&logoColor=white)
![Render](https://img.shields.io/badge/Render-46E3B7?style=flat-square&logo=render&logoColor=white)

</div>

---

## 📌 Overview

**EcoTrace** is a full-stack e-waste collection and recycling management platform designed to simplify the process of collecting, tracking and managing electronic waste.

The platform provides separate dashboards for **Customers**, **Collectors**, **Recyclers** and **Administrators**, enabling coordinated operations from pickup request creation to collection verification and recycling documentation.

By integrating **GPS-based verification**, **secure authentication**, **notification management**, **QR-based traceability** and **AI-powered assistance**, EcoTrace aims to make electronic waste management more transparent, organized and accessible.

---

## 🎯 Problem Statement

Improper electronic waste disposal creates environmental challenges and makes it difficult to track how discarded electronic products are collected and processed.

Traditional collection processes can involve:

- ❌ Lack of organized pickup coordination
- ❌ Difficulty tracking collection requests
- ❌ Limited visibility into collection activities
- ❌ Challenges verifying actual pickup locations
- ❌ Inadequate digital documentation of recycling activities

---

## 💡 Our Solution

EcoTrace provides a **centralized digital platform** that connects all stakeholders and manages the e-waste collection lifecycle through dedicated role-based dashboards — from request creation to verified collection and documented recycling.

---

## ✨ Key Features

### 👤 Customer Module
- Secure account registration and login
- Submit electronic waste pickup requests
- Provide pickup location and item information
- Track pickup request progress
- View collection-related notifications
- Access environmental impact information

### 🚚 Collector Module
- Secure collector registration and login
- View pickup requests assigned by the administrator
- Access customer and pickup location details
- Capture pickup photo evidence through the application
- Verify collection locations using GPS
- Validate pickup proximity using a **150-metre geofence**
- Update collection status
- Receive and manage notifications

### ♻️ Recycler Module
- Dedicated recycler dashboard
- View collected e-waste records
- Manage recycling and processing activities
- Upload recycling certificates and supporting documents
- Maintain recycling documentation
- Receive relevant notifications

### 🛡️ Admin Module
- Centralized administrative dashboard
- Monitor customer pickup requests
- Review and accept collection requests
- Assign collectors to pickup requests
- Manage collector approvals
- Manage recycler records and access
- Monitor collection activities and system operations
- Track platform notifications

### 🤖 AI-Powered Assistance
- Integrated **Google Gemini API**
- AI-powered chatbot assistance
- Helps users interact with the platform and understand its functionality
- API credentials managed through environment variables

### 📍 GPS-Based Pickup Verification
- Capture the collector's current GPS location
- Compare collector coordinates with the registered pickup location
- Calculate geographical distance using the **Haversine formula**
- Apply a **150-metre geofence** for pickup proximity verification
- Maintain digital evidence for collection activities

### 🔔 Notification Management
- Role-based notifications
- Read and unread notification tracking
- Persistent notification status
- Notification badge count updates
- Notification navigation to relevant application pages

### 🔐 Security & Traceability
- JWT-based authentication
- Role-based access control (RBAC)
- Protected backend API endpoints
- Secure password handling
- Supabase database security policies
- Private file storage with signed URLs
- Backend-side validation
- QR-based traceability support
- Environment-based secret management

---

## 🏗️ System Architecture

EcoTrace follows a **layered full-stack architecture**.

```text
                        ECO TRACE PLATFORM
                                │
        ┌───────────────────────┼───────────────────────┐
        │                       │                       │
     Customer               Collector               Recycler
        │                       │                       │
        └───────────────────────┼───────────────────────┘
                                │
                              Admin
                                │
                                ▼
                        REACT FRONTEND
                    React + TypeScript + Vite
                                │
                            REST API
                                │
                                ▼
                        FASTAPI BACKEND
                          Python + SQLAlchemy
                                │
                ┌───────────────┴───────────────┐
                ▼                               ▼
        SUPABASE DATABASE               SUPABASE STORAGE
          PostgreSQL                       Private Files

        External Integrations:
        • Google Gemini AI
        • GPS Location Services
        • QR Traceability

        Deployment:
        • Frontend  → Vercel
        • Backend   → Render
        • Source    → GitHub
