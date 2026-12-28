"""QR code SVG/PNG data-URL generation for EcoTrace Digital Passports."""
import base64
import io
from typing import Optional


def generate_qr_data_url(qr_payload: str) -> Optional[str]:
    """Generates a base64 PNG data URL using Python qrcode when installed."""
    try:
        import qrcode

        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8,
            border=2,
        )
        qr.add_data(qr_payload)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#0B2E22", back_color="#FFFFFF")
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
        return f"data:image/png;base64,{encoded}"
    except Exception:
        return None
