import logging
import requests
from decouple import config

logger = logging.getLogger(__name__)

AT_USERNAME = config("AT_USERNAME", default="sandbox")
AT_API_KEY = config("AT_API_KEY", default="")
AT_SENDER_ID = config("AT_SENDER_ID", default="")
AT_BASE_URL = config(
    "AT_BASE_URL",
    default="https://api.africastalking.com/version1/messaging",
)


def _normalize_phone(phone: str) -> str:
    """Africa's Talking inahitaji format +255XXXXXXXXX"""
    p = phone.strip().replace(" ", "").replace("-", "")
    if p.startswith("0"):
        p = "+255" + p[1:]
    elif not p.startswith("+"):
        p = "+" + p
    return p


def send_sms(phone: str, message: str) -> dict:
    """
    Tuma SMS kupitia Africa's Talking.
    Returns dict: {"ok": bool, "message_id": str | None, "error": str | None}
    """
    if not AT_API_KEY:
        logger.warning("[SMS] AT_API_KEY haipo — demo mode")
        print(f"\n[SMS DEMO] → {phone}\n{message}\n")
        return {"ok": True, "message_id": "demo", "error": None}

    to = _normalize_phone(phone)

    payload = {
        "username": AT_USERNAME,
        "to": to,
        "message": message,
    }
    if AT_SENDER_ID:
        payload["from"] = AT_SENDER_ID

    headers = {
        "apiKey": AT_API_KEY,
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
    }

    try:
        resp = requests.post(
            AT_BASE_URL,
            data=payload,
            headers=headers,
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()

        # Structure ya Africa's Talking:
        # {
        #   "SMSMessageData": {
        #     "Message": "Sent to 1/1 Total Cost: TZS 20",
        #     "Recipients": [
        #       {"statusCode": 101, "status": "Success", "messageId": "...", "number": "+255..."}
        #     ]
        #   }
        # }
        sms = data.get("SMSMessageData", {})
        recipients = sms.get("Recipients", [])
        if recipients and recipients[0].get("status") == "Success":
            mid = recipients[0].get("messageId", "")
            logger.info(f"[SMS] Sent to {to}: {mid}")
            return {"ok": True, "message_id": mid, "error": None}

        err = recipients[0].get("status", sms.get("Message", "unknown")) if recipients else "no_recipient"
        logger.error(f"[SMS] Failed for {to}: {err}")
        return {"ok": False, "message_id": None, "error": err}

    except requests.RequestException as e:
        logger.exception(f"[SMS] Network error: {e}")
        return {"ok": False, "message_id": None, "error": str(e)}


def send_otp_sms(phone: str, code: str, purpose: str) -> dict:
    """Message ya OTP — kwa register au reset."""
    if purpose == "REGISTER":
        msg = (
            f"Mfumo wa Hazina — Mtaa wa Kwembe\n"
            f"OTP yako ya kuthibitisha akaunti ni: {code}\n"
            f"Halali kwa dakika 5. Usisambaze."
        )
    else:
        msg = (
            f"Mfumo wa Hazina — Mtaa wa Kwembe\n"
            f"OTP yako ya kubadilisha neno la siri ni: {code}\n"
            f"Halali kwa dakika 5. Usisambaze."
        )
    return send_sms(phone, msg)