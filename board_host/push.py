import base64
import json
import logging
import os
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit

import re
import time

import streamlit as st
import streamlit.components.v1 as components
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from pywebpush import WebPushException, webpush

bridge = components.declare_component("board_alert_identity", path=str(Path(__file__).with_name("bridge")))
DATA = Path(os.environ.get("BOARD_DATA", "/var/data/board"))


def encode(value):
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def database():
    DATA.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATA / "alerts.sqlite3")
    db.execute("CREATE TABLE IF NOT EXISTS devices(endpoint TEXT PRIMARY KEY, username TEXT, technician TEXT, subscription TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS signing(id INTEGER PRIMARY KEY, private TEXT, public TEXT)")
    return db


@st.cache_resource
def keys():
    with closing(database()) as db, db:
        key = ec.generate_private_key(ec.SECP256R1())
        private = encode(key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        public = encode(key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint))
        db.execute("INSERT OR IGNORE INTO signing VALUES(1,?,?)", (private, public))
        return db.execute("SELECT private,public FROM signing WHERE id=1").fetchone()


APNS_TOKEN = re.compile(r"[0-9a-fA-F]{64,200}")


def valid_subscription(sub):
    if isinstance(sub, dict) and isinstance(sub.get("apns"), str):
        return bool(APNS_TOKEN.fullmatch(sub["apns"]))
    if not isinstance(sub, dict) or not isinstance(sub.get("endpoint"), str):
        return False
    url = urlsplit(sub["endpoint"])
    if url.scheme != "https" or url.netloc not in {"web.push.apple.com","fcm.googleapis.com","updates.push.services.mozilla.com"}:
        return False
    k = sub.get("keys")
    return isinstance(k, dict) and all(isinstance(k.get(i), str) and 0 < len(k[i]) < 256 for i in ("p256dh","auth"))


def enrol(username, role, technician):
    if role != "technician" or not technician:
        return
    session = st.session_state.setdefault("board_pair_nonce", secrets.token_urlsafe(32))
    ack = st.session_state.get("board_paired", "")
    result = bridge(user=username, token=session, key="board_push_registration",
                    public_key=keys()[1], ack=bool(ack), error="", default=None)
    if not isinstance(result, dict) or result.get("token") != session:
        return
    sub = result.get("subscription")
    if not valid_subscription(sub):
        st.warning("This device's push service could not be registered.")
        return
    endpoint = "apns:" + sub["apns"].lower() if "apns" in sub else sub["endpoint"]
    if endpoint == ack:
        return
    with closing(database()) as db, db:
        db.execute("INSERT OR REPLACE INTO devices VALUES(?,?,?,?)",
                   (endpoint, username, technician, json.dumps(sub)))
    st.session_state.board_paired = endpoint
    st.rerun()


class ApnsError(Exception):
    def __init__(self, status, reason):
        super().__init__(f"{status} {reason}")
        self.status, self.reason = status, reason


@st.cache_resource
def apns_state():
    return {"token": "", "issued": 0.0}


def apns_jwt():
    """Signed provider token for Apple Push (refreshed every 40 minutes)."""
    state = apns_state()
    if state["token"] and time.time() - state["issued"] < 2400:
        return state["token"]
    raw_key = os.environ["APNS_KEY"].replace("\\n", "\n").strip().encode()
    key = serialization.load_pem_private_key(raw_key, password=None)
    issued = int(time.time())
    header = encode(json.dumps({"alg": "ES256", "kid": os.environ["APNS_KEY_ID"]}).encode())
    claims = encode(json.dumps({"iss": os.environ["APNS_TEAM_ID"], "iat": issued}).encode())
    r, s = decode_dss_signature(key.sign(f"{header}.{claims}".encode(), ec.ECDSA(hashes.SHA256())))
    token = f"{header}.{claims}.{encode(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"
    state.update(token=token, issued=time.time())
    return token


@st.cache_resource
def apns_client():
    import httpx
    return httpx.Client(http2=True, timeout=8)


def send_apns(device_token, task_id):
    host = os.environ.get("APNS_HOST", "api.push.apple.com")
    body = {"aps": {"alert": {"title": "New task assigned",
                              "body": "Open your task board to view the assignment."},
                    "sound": "default"},
            "id": str(task_id)}
    response = apns_client().post(
        f"https://{host}/3/device/{device_token}", json=body,
        headers={"authorization": f"bearer {apns_jwt()}", "apns-topic": os.environ["APNS_TOPIC"],
                 "apns-push-type": "alert", "apns-priority": "10",
                 "apns-expiration": str(int(time.time()) + 86400)})
    if response.status_code != 200:
        try:
            reason = response.json().get("reason", "")
        except ValueError:
            reason = ""
        raise ApnsError(response.status_code, reason)


def apns_configured():
    return all(os.environ.get(k) for k in ("APNS_KEY", "APNS_KEY_ID", "APNS_TEAM_ID", "APNS_TOPIC"))


def notify_assignment(technician, task_id):
    from sheets import get_users
    try:
        with closing(database()) as db, db:
            devices = db.execute("SELECT endpoint,username,subscription FROM devices WHERE technician=?", (technician,)).fetchall()
            accounts = get_users() if devices else {}
            sent = 0
            failed = 0
            for endpoint, username, raw in devices:
                account = accounts.get(username, {})
                if account.get("technician") != technician or account.get("role") not in ("", "technician"):
                    db.execute("DELETE FROM devices WHERE endpoint=?", (endpoint,))
                    continue
                if endpoint.startswith("apns:"):
                    if not apns_configured():
                        failed += 1
                        continue
                    try:
                        send_apns(endpoint[5:], task_id)
                        sent += 1
                    except ApnsError as exc:
                        failed += 1
                        if exc.status == 410 or exc.reason in ("BadDeviceToken", "Unregistered", "DeviceTokenNotForTopic"):
                            db.execute("DELETE FROM devices WHERE endpoint=?", (endpoint,))
                    except Exception as exc:
                        failed += 1
                        logging.warning("Apple push failed (%s)", type(exc).__name__)
                    continue
                try:
                    webpush(subscription_info=json.loads(raw), data=json.dumps({"id":str(task_id)}),
                            vapid_private_key=keys()[0], vapid_claims={"sub":os.environ["PUSH_CONTACT"]},
                            ttl=86400, headers={"Urgency":"high"}, timeout=8)
                    sent += 1
                except WebPushException as exc:
                    failed += 1
                    if getattr(exc.response,"status_code",None) in (404,410):
                        db.execute("DELETE FROM devices WHERE endpoint=?", (endpoint,))
            if failed or not sent:
                st.session_state.board_push_notice = "Task saved. One or more phones need attention." if failed else "Task saved. This technician has no registered phone."
    except Exception as exc:
        logging.warning("Push delivery failed (%s)",type(exc).__name__)
        st.session_state.board_push_notice = "Task saved. Lock-screen delivery could not be confirmed."
