"""Gemini AI Assistant backend service.
SECURITY:
- GEMINI_API_KEY is read strictly from backend env vars; never exposed to clients.
- Retrieves ONLY minimal, authorized, role-scoped context from the database.
- NEVER mutates database records, approves pickups, verifies OTPs, or verifies certificates.
- Handles missing key, invalid key, quota exhaustion (429), and timeouts gracefully.
"""
from datetime import datetime, timedelta, timezone
import logging
from typing import Any, Dict, List, Optional
import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import (
    Alert,
    Assignment,
    Certificate,
    PickupRequest,
    RecyclerProfile,
    User,
)
from app.schemas.operations import AiChatMessage, AiSuggestedAction


def _build_safe_live_context(db: Session, user: Optional[User]) -> tuple[str, bool]:
    """Returns strictly scoped minimal context for the authenticated user."""
    if not user:
        return (
            "User is unauthenticated (public visitor). No private account or pickup data available.",
            False,
        )

    role = user.role
    if role == "customer":
        pickups = (
            db.query(PickupRequest)
            .filter(PickupRequest.customer_id == user.id)
            .order_by(PickupRequest.created_at.desc())
            .limit(8)
            .all()
        )
        if not pickups:
            return ("Customer has 0 pickup requests currently.", True)
        lines = [f"Customer pickup requests ({len(pickups)} recent):"]
        for p in pickups:
            lines.append(
                f"- {p.request_code}: {p.item_name} ({p.category}, qty {p.quantity}), "
                f"status={p.status}, validation={p.validation_status}, date={p.preferred_date}"
            )
        return ("\n".join(lines), True)

    if role == "collector":
        assignments = (
            db.query(Assignment)
            .filter(Assignment.collector_id == user.id, Assignment.is_active.is_(True))
            .limit(10)
            .all()
        )
        if not assignments:
            return ("Collector has 0 active assigned pickups.", True)
        lines = [f"Collector active assignments ({len(assignments)}):"]
        for a in assignments:
            p = db.query(PickupRequest).filter(PickupRequest.id == a.pickup_request_id).first()
            label = f"{p.request_code} ({p.item_name}, {p.city}, slot {p.preferred_time_slot})" if p else a.pickup_request_id
            lines.append(f"- {label}: assignment_status={a.status}, distance_km={a.distance_km}")
        return ("\n".join(lines), True)

    if role == "recycler":
        rec = db.query(RecyclerProfile).filter(RecyclerProfile.user_id == user.id).first()
        if not rec:
            return ("Recycler facility profile not yet linked.", True)
        waiting = (
            db.query(PickupRequest)
            .filter(PickupRequest.assigned_recycler_id == rec.id, PickupRequest.status == "collected")
            .count()
        )
        received = (
            db.query(PickupRequest)
            .filter(PickupRequest.assigned_recycler_id == rec.id, PickupRequest.status == "received")
            .count()
        )
        pending_certs = (
            db.query(Certificate)
            .filter(Certificate.recycler_id == rec.id, Certificate.status == "pending_verification")
            .count()
        )
        return (
            f"Recycler facility: {rec.facility_name}\n"
            f"- Items waiting for receipt (collected): {waiting}\n"
            f"- Items received and awaiting processing: {received}\n"
            f"- Certificates pending Admin verification: {pending_certs}",
            True,
        )

    if role == "admin":
        pending = db.query(PickupRequest).filter(PickupRequest.status.in_(["pending", "needs_review"])).count()
        unassigned = db.query(PickupRequest).filter(PickupRequest.status.in_(["approved", "assignment_failed"])).count()
        open_alerts = db.query(Alert).filter(Alert.status == "open").count()
        pending_certs = db.query(Certificate).filter(Certificate.status == "pending_verification").count()
        return (
            f"Admin platform summary:\n"
            f"- Pending / needs review requests: {pending}\n"
            f"- Unassigned / failed assignment requests: {unassigned}\n"
            f"- Unresolved safety alerts: {open_alerts}\n"
            f"- Certificates awaiting verification: {pending_certs}",
            True,
        )

    return ("No context available for role.", False)


def _derive_suggested_actions(message: str, role: str) -> List[AiSuggestedAction]:
    msg = message.lower()
    actions: List[AiSuggestedAction] = []

    if role == "customer":
        if any(w in msg for w in ["book", "schedule", "new pickup"]):
            actions.append(AiSuggestedAction(type="navigate", label="Open Book Pickup", target="/customer/book"))
        if any(w in msg for w in ["my item", "passport", "qr", "certificate", "track"]):
            actions.append(AiSuggestedAction(type="navigate", label="Open My Items / Passports", target="/customer/items"))
        if any(w in msg for w in ["cancel"]):
            actions.append(
                AiSuggestedAction(
                    type="confirm_required",
                    label="Review pickup to cancel (requires confirmation)",
                    target="/customer/dashboard",
                    requires_confirmation=True,
                )
            )
        if any(w in msg for w in ["complaint", "issue", "problem", "report"]):
            actions.append(AiSuggestedAction(type="navigate", label="Open Complaints", target="/customer/complaints"))
    elif role == "collector":
        if any(w in msg for w in ["assigned", "pickup", "visit", "pending"]):
            actions.append(AiSuggestedAction(type="navigate", label="Open Assigned Pickups", target="/collector/assignments"))
        if any(w in msg for w in ["trip", "gps", "photo", "proof", "handover", "collect"]):
            actions.append(AiSuggestedAction(type="navigate", label="Open Active Trip", target="/collector/trip"))
        if any(w in msg for w in ["sos", "safety", "emergency", "check-in"]):
            actions.append(AiSuggestedAction(type="navigate", label="Open Safety Center", target="/collector/safety"))
    elif role == "recycler":
        if any(w in msg for w in ["scan", "qr"]):
            actions.append(AiSuggestedAction(type="navigate", label="Open QR Scanner", target="/recycler/scan"))
        if any(w in msg for w in ["incoming", "receipt", "waiting"]):
            actions.append(AiSuggestedAction(type="navigate", label="Open Incoming Items", target="/recycler/incoming"))
        if any(w in msg for w in ["certificate", "upload"]):
            actions.append(AiSuggestedAction(type="navigate", label="Open Certificates", target="/recycler/certificates"))
    elif role == "admin":
        if any(w in msg for w in ["pending", "review", "unassigned", "request"]):
            actions.append(AiSuggestedAction(type="navigate", label="Open Requests Queue", target="/admin/requests"))
        if any(w in msg for w in ["alert", "safety", "sos"]):
            actions.append(AiSuggestedAction(type="navigate", label="Open Safety Alerts", target="/admin/safety-alerts"))
        if any(w in msg for w in ["bulk", "group", "route"]):
            actions.append(AiSuggestedAction(type="navigate", label="Open Bulk Pickups", target="/admin/bulk"))
    else:
        if any(w in msg for w in ["track", "passport", "qr"]):
            actions.append(AiSuggestedAction(type="navigate", label="Track an Item", target="/track"))
        if any(w in msg for w in ["book", "sign in", "login"]):
            actions.append(AiSuggestedAction(type="navigate", label="Sign In to Book", target="/login"))

    return actions[:3]


def _build_system_instruction(role: str, language: str, live_context: str) -> str:
    lang_rule = (
        "Reply in Tamil (தமிழ்) with clear, simple wording."
        if language == "ta"
        else "Reply in clear, concise English."
    )
    return (
        "You are EcoTrace AI Assistant for the EcoTrace Smart E-Waste Collection and Tracking Platform.\n"
        f"Current authenticated user role: {role}.\n"
        f"{lang_rule}\n"
        "PLATFORM WORKFLOW KNOWLEDGE:\n"
        "- Lifecycle: Customer Request -> Automated Validation -> Smart Collector Assignment (Haversine distance & workload) -> "
        "Collector In-App Collection-Proof Photo & Automatic GPS Geofence Verification -> Unique QR Passport -> Authorized Recycler Receipt & Processing -> Admin-Verified Digital Certificate.\n"
        "- Roles: Customers book e-waste pickups (laptops, smartphones, TVs, appliances, batteries, cables, etc.) and track QR passports. "
        "Collectors accept/reject assignments, navigate via map pin, capture collection-proof photos with automatic GPS verification to complete handover, and log safety check-ins or SOS (112 India emergency). "
        "Authorized Recyclers scan QR passports, record physical receipt/measured weight/processing notes, and upload certificates. "
        "Admins review requests, approve collectors/recyclers, manually reassign if needed, and exclusively verify recycling certificates.\n"
        "STRICT RULES:\n"
        "1. Never invent pickup statuses, weights, collector assignments, statistics, or certificates.\n"
        "2. Only cite account/pickup facts explicitly provided in LIVE_CONTEXT below; if missing, state clearly that data is unavailable or ask the user to sign in.\n"
        "3. Never claim you can approve pickups, assign collectors, verify collection photos/GPS, change statuses, or verify certificates.\n"
        "4. Never guarantee emergency service response for SOS alerts; remind collectors they can call 112 in India for emergencies.\n"
        "5. Never ask customers for estimated weight during booking — weight is measured by collectors/recyclers.\n"
        "6. Keep answers helpful, accurate, and tailored to the user's role.\n"
        f"\nLIVE_CONTEXT (authorized data only):\n{live_context}\n"
    )


def _normalize_gemini_contents(
    history: Optional[List[AiChatMessage]],
    current_message: str,
    max_message_len: int,
) -> List[Dict[str, Any]]:
    """Build valid alternating user/model turns ending with the current user message."""
    clean_current = current_message.strip()[:max_message_len]
    turns: List[Dict[str, Any]] = []

    raw_history = list(history or [])[-8:]
    for idx, h in enumerate(raw_history):
        text = (h.content or "").strip()[:1000]
        if not text:
            continue
        gemini_role = "model" if h.role == "assistant" else "user"
        # Skip trailing history entry if the client already appended the active prompt to history
        if idx == len(raw_history) - 1 and gemini_role == "user" and text == clean_current:
            continue
        # Gemini requires conversation turns to start with a user message
        if not turns and gemini_role == "model":
            continue
        # Merge consecutive same-role messages so roles strictly alternate
        if turns and turns[-1]["role"] == gemini_role:
            turns[-1]["parts"][0]["text"] += f"\n{text}"
        else:
            turns.append({"role": gemini_role, "parts": [{"text": text}]})

    if turns and turns[-1]["role"] == "user":
        turns[-1]["parts"][0]["text"] += f"\n{clean_current}"
    else:
        turns.append({"role": "user", "parts": [{"text": clean_current}]})
    return turns


logger = logging.getLogger("ecotrace.ai")

_MODEL_CACHE: Dict[str, Any] = {"model": None, "candidates": [], "expires_at": None}
_EXCLUDED_MODEL_TOKENS = (
    "embedding",
    "aqa",
    "imagen",
    "veo",
    "tts",
    "audio",
    "computer-use",
    "robotics",
    "learnlm",
)
_PREFERRED_MODEL_ORDER = (
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3-flash-preview",
    "gemini-3-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.0-flash-lite",
    "gemini-2.0-flash",
    "gemini-1.5-flash",
)


def _rank_discovered_models(raw_models: List[Dict[str, Any]]) -> List[str]:
    eligible: List[str] = []
    for item in raw_models:
        name = str(item.get("name") or "").strip()
        if name.startswith("models/"):
            name = name[len("models/"):]
        if not name or not name.startswith("gemini"):
            continue
        methods = item.get("supportedGenerationMethods") or []
        if "generateContent" not in methods:
            continue
        lower = name.lower()
        if any(tok in lower for tok in _EXCLUDED_MODEL_TOKENS):
            continue
        eligible.append(name)

    def _sort_key(model_name: str) -> tuple[int, int, str]:
        lower = model_name.lower()
        for idx, pref in enumerate(_PREFERRED_MODEL_ORDER):
            if lower == pref:
                return (0, idx, lower)
        if "flash" in lower and "lite" in lower:
            return (1, 0, lower)
        if "flash" in lower:
            return (1, 1, lower)
        return (2, 0, lower)

    eligible.sort(key=_sort_key)
    return eligible


async def _discover_models(client: httpx.AsyncClient, api_key: str) -> List[str]:
    now = datetime.now(timezone.utc)
    if (
        _MODEL_CACHE["candidates"]
        and _MODEL_CACHE["expires_at"]
        and now < _MODEL_CACHE["expires_at"]
    ):
        return list(_MODEL_CACHE["candidates"])

    try:
        resp = await client.get(
            "https://generativelanguage.googleapis.com/v1beta/models",
            headers={"x-goog-api-key": api_key},
        )
        if resp.status_code < 300:
            ranked = _rank_discovered_models(resp.json().get("models") or [])
            if ranked:
                _MODEL_CACHE["candidates"] = ranked[:5]
                _MODEL_CACHE["expires_at"] = now + timedelta(minutes=30)
                logger.info("Discovered Gemini models: %s", _MODEL_CACHE["candidates"])
                return list(_MODEL_CACHE["candidates"])
        else:
            logger.warning("Gemini ListModels returned HTTP %s", resp.status_code)
    except Exception as exc:
        logger.warning("Gemini ListModels failed: %s", type(exc).__name__)
    return []


def get_ai_health() -> Dict[str, Any]:
    configured = bool(
        settings.gemini_api_key
        and settings.gemini_api_key.strip()
        and settings.gemini_api_key != "your_gemini_api_key"
    )
    active_model = _MODEL_CACHE.get("model") or settings.gemini_model
    return {
        "status": "configured" if configured else "unconfigured",
        "provider": "gemini",
        "model": active_model,
        "key_present": configured,
        "note": (
            "Gemini backend integration is configured."
            if configured
            else "GEMINI_API_KEY is not set in backend environment. Core EcoTrace features remain fully operational."
        ),
    }


async def generate_ai_reply(
    db: Session,
    *,
    message: str,
    user: Optional[User],
    language: str = "en",
    history: Optional[List[AiChatMessage]] = None,
) -> Dict[str, Any]:
    role = user.role if user else "public"
    live_context, live_data_used = _build_safe_live_context(db, user)
    suggested_actions = _derive_suggested_actions(message, role)

    api_key = (settings.gemini_api_key or "").strip().strip('"').strip("'")
    if not api_key or api_key == "your_gemini_api_key":
        # Honest fallback message — does NOT pretend Gemini answered
        return {
            "reply": (
                "EcoTrace AI (Gemini) is not configured yet because GEMINI_API_KEY is not set on the server. "
                "You can continue using all EcoTrace features normally, or configure a free-tier Gemini API key in Render / backend .env."
            ),
            "provider": "unconfigured",
            "model": None,
            "language": language,
            "role_context": role,
            "suggested_actions": [a.model_dump() for a in suggested_actions],
            "live_data_used": False,
            "disclaimer": "Live AI unavailable while GEMINI_API_KEY is unconfigured.",
            "error_type": "unconfigured",
        }

    system_instruction = _build_system_instruction(role, language, live_context)
    contents = _normalize_gemini_contents(history, message, settings.ai_max_message_length)
    payload = {
        "system_instruction": {"parts": [{"text": system_instruction}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 700},
    }

    primary_model = (_MODEL_CACHE.get("model") or settings.gemini_model or "gemini-2.5-flash").strip()
    model_candidates: List[str] = []
    for candidate in (
        primary_model,
        settings.gemini_model,
        "gemini-3.5-flash-lite",
        "gemini-2.5-flash",
        "gemini-2.0-flash",
    ):
        cleaned = (candidate or "").strip()
        if cleaned and cleaned not in model_candidates:
            model_candidates.append(cleaned)

    used_model = primary_model
    resp: Optional[httpx.Response] = None
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            for candidate_model in model_candidates:
                used_model = candidate_model
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{candidate_model}:generateContent"
                resp = await client.post(url, headers=headers, json=payload)
                if resp.status_code != 404:
                    break

            # If hardcoded/env candidates returned 404, query ListModels for the active API key and retry
            if resp is not None and resp.status_code == 404:
                discovered = await _discover_models(client, api_key)
                tried = set(model_candidates)
                for disc_model in [m for m in discovered if m not in tried][:3]:
                    used_model = disc_model
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{disc_model}:generateContent"
                    resp = await client.post(url, headers=headers, json=payload)
                    if resp.status_code != 404:
                        break

        assert resp is not None
        if resp.status_code == 429:
            return {
                "reply": (
                    "The Gemini free-tier quota is temporarily exhausted. "
                    "Please wait a moment and retry. All core EcoTrace booking, tracking, and dashboard features remain available."
                ),
                "provider": "gemini",
                "model": used_model,
                "language": language,
                "role_context": role,
                "suggested_actions": [a.model_dump() for a in suggested_actions],
                "live_data_used": False,
                "disclaimer": "Quota exhausted — no billing was activated.",
                "error_type": "quota_exceeded",
            }
        if resp.status_code in (401, 403):
            return {
                "reply": (
                    "The configured Gemini API key could not be authorized. "
                    "Please check GEMINI_API_KEY in backend environment variables. EcoTrace continues working normally."
                ),
                "provider": "gemini",
                "model": used_model,
                "language": language,
                "role_context": role,
                "suggested_actions": [a.model_dump() for a in suggested_actions],
                "live_data_used": False,
                "disclaimer": "Authentication error with AI provider.",
                "error_type": "auth_error",
            }
        if resp.status_code >= 400:
            return {
                "reply": (
                    "EcoTrace AI Assistant is temporarily unavailable right now. "
                    "Please click Retry or use the navigation menu to continue managing your e-waste requests."
                ),
                "provider": "gemini",
                "model": used_model,
                "language": language,
                "role_context": role,
                "suggested_actions": [a.model_dump() for a in suggested_actions],
                "live_data_used": False,
                "disclaimer": f"Upstream AI returned HTTP {resp.status_code}.",
                "error_type": "upstream_error",
            }

        data = resp.json()
        _MODEL_CACHE["model"] = used_model
        _MODEL_CACHE["expires_at"] = datetime.now(timezone.utc) + timedelta(minutes=30)
        candidates = data.get("candidates") or []
        parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
        text = "".join(p.get("text", "") for p in parts).strip()
        if not text:
            text = "I could not generate a response for that question. Please try rephrasing."

        return {
            "reply": text,
            "provider": "gemini",
            "model": used_model,
            "language": language,
            "role_context": role,
            "suggested_actions": [a.model_dump() for a in suggested_actions],
            "live_data_used": live_data_used,
            "disclaimer": "AI cannot approve pickups, verify collection proof, change statuses, or guarantee emergency response.",
            "error_type": None,
        }

    except httpx.TimeoutException:
        return {
            "reply": (
                "The Gemini service timed out before responding. "
                "Please retry your message — all other EcoTrace features continue working normally."
            ),
            "provider": "gemini",
            "model": used_model,
            "language": language,
            "role_context": role,
            "suggested_actions": [a.model_dump() for a in suggested_actions],
            "live_data_used": False,
            "disclaimer": "Timeout contacting AI provider.",
            "error_type": "timeout",
        }
    except httpx.RequestError:
        return {
            "reply": (
                "Could not reach the Gemini service right now. "
                "Please check connectivity or retry — all other EcoTrace features continue to work normally."
            ),
            "provider": "gemini",
            "model": used_model,
            "language": language,
            "role_context": role,
            "suggested_actions": [a.model_dump() for a in suggested_actions],
            "live_data_used": False,
            "disclaimer": "Network error contacting AI provider.",
            "error_type": "network_error",
        }
