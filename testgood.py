import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import nexa
from java import jclass, dynamic_proxy

# ==========================================================
# MANAGED DATA BLOCK
# The separate Admin Manager will update ONLY this block
# through the GitHub Contents API. Keep the marker comments.
# ==========================================================
# === BEGIN MANAGED DATA ===
MASTER_KEY = "PREYONKORNEXATRIAL"
MASTER_EXPIRY = "2026-12-20 11:59 PM"

# Each user's password/name is the dictionary key.
# Each user can own up to total_devices records.
# Device expiry is controlled by that device's date + time.
# 'name' is only a comment; it does not affect permission.
ALLOWED_USERS = {
    "Sowrov12": {
        "expiry": "2027-01-15 02:00 PM",
        "total_devices": 10,
        "devices": [
            # Example:
            # {
            #     "device_id": "410728cb4351e78c",
            #     "date": "2027-01-10",
            #     "time": "11:30 PM",
            #     "name": "My phone",
            # },
        ],
    },
    "Sumon55": {
        "expiry": "2027-02-15 11:59 PM",
        "total_devices": 10,
        "devices": [],
    },
}
# === END MANAGED DATA ===

CHANNEL_URL = "https://t.me/auranumberbot"
CONTACT_INFO = (
    "AURA FAMILY\n"
    "Telegram: @NexaSupport134\n"
    "Telegram: @FACEBOOK983\n"
    "Channel: https://t.me/auranumberbot\n"
    "Group: https://t.me/FBID1M"
)

BD_TZ = timezone(timedelta(hours=6))


def get_android_context():
    context = None
    try:
        Python = jclass("com.chaquo.python.Python")
        context = Python.getPlatform().getApplication()
    except Exception:
        pass

    if context is None:
        ActivityThread = jclass("android.app.ActivityThread")
        context = ActivityThread.currentApplication()

    if context is None:
        raise RuntimeError("Unable to access Android context.")
    return context


def get_main_activity():
    try:
        app = get_android_context()
        bridge_cls = app.getClassLoader().loadClass("com.nexabrowse01.app.BrowserBridge")

        try:
            field = bridge_cls.getDeclaredField("activityRef")
            field.setAccessible(True)
            ref = field.get(None)
            if ref is not None:
                act = ref.get()
                if act is not None:
                    return act
        except Exception:
            pass

        Modifier = jclass("java.lang.reflect.Modifier")
        WeakReference = jclass("java.lang.ref.WeakReference")
        Activity = jclass("android.app.Activity")

        for field in bridge_cls.getDeclaredFields():
            try:
                if not Modifier.isStatic(field.getModifiers()):
                    continue
                field.setAccessible(True)
                val = field.get(None)
                if val is None:
                    continue
                if isinstance(val, WeakReference):
                    val = val.get()
                if val is not None and isinstance(val, Activity):
                    return val
            except Exception:
                continue
    except Exception:
        pass
    return None


def show_native_alert(title, message):
    activity = get_main_activity()
    if activity is None:
        nexa.gui.alert(title, message)
        return

    AlertDialogBuilder = jclass("android.app.AlertDialog$Builder")
    Runnable = jclass("java.lang.Runnable")
    shown = threading.Event()
    err = {"msg": None}

    class ShowAlertRunnable(dynamic_proxy(Runnable)):
        def __init__(self):
            super().__init__()

        def run(self):
            try:
                if not activity.isFinishing():
                    builder = AlertDialogBuilder(activity)
                    builder.setTitle(str(title))
                    builder.setMessage(str(message))
                    builder.setCancelable(True)
                    builder.setPositiveButton("OK", None)
                    builder.show()
            except Exception as exc:
                err["msg"] = str(exc)
            finally:
                shown.set()

    activity.runOnUiThread(ShowAlertRunnable())
    shown.wait(3.0)
    if err["msg"]:
        print(f"Native alert error: {err['msg']}")
        nexa.gui.alert(title, message)


def show_native_toast(message):
    activity = get_main_activity()
    if activity is None:
        return

    Toast = jclass("android.widget.Toast")
    Runnable = jclass("java.lang.Runnable")
    done = threading.Event()

    class ShowToastRunnable(dynamic_proxy(Runnable)):
        def __init__(self):
            super().__init__()

        def run(self):
            try:
                Toast.makeText(activity, str(message), Toast.LENGTH_SHORT).show()
            except Exception:
                pass
            finally:
                done.set()

    activity.runOnUiThread(ShowToastRunnable())
    done.wait(2.0)


def get_android_id():
    context = get_android_context()
    Secure = jclass("android.provider.Settings$Secure")
    android_id = Secure.getString(context.getContentResolver(), Secure.ANDROID_ID)
    return str(android_id).strip() if android_id is not None else ""


def copy_android_id(android_id):
    try:
        nexa.app.copy(android_id, "Android ID")
        show_native_toast("Android ID copied")
    except Exception:
        pass


def open_external_url(url):
    try:
        context = get_android_context()
        Intent = jclass("android.content.Intent")
        Uri = jclass("android.net.Uri")
        intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        context.startActivity(intent)
    except Exception as exc:
        print(f"Could not open external link: {exc}")


def get_online_bd_datetime():
    endpoints = [
        "https://www.google.com/generate_204",
        "https://www.cloudflare.com",
        "https://1.1.1.1",
        "https://www.microsoft.com",
    ]
    for url in endpoints:
        date_header = None
        try:
            req = urllib.request.Request(
                url,
                method="HEAD",
                headers={"User-Agent": "Mozilla/5.0"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                date_header = resp.headers.get("Date")
        except urllib.error.HTTPError as err:
            date_header = err.headers.get("Date") if err.headers else None
        except Exception:
            continue

        if date_header:
            try:
                dt = parsedate_to_datetime(date_header)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(BD_TZ)
            except Exception:
                continue

    return None


def parse_expiry_datetime(expiry_str):
    cleaned = " ".join(str(expiry_str).strip().upper().split())
    formats = (
        "%Y-%m-%d %I:%M:%S %p",
        "%Y-%m-%d %I:%M %p",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
    )
    for fmt in formats:
        try:
            dt = datetime.strptime(cleaned, fmt)
            if fmt == "%Y-%m-%d":
                dt = dt.replace(hour=23, minute=59, second=59)
            return dt.replace(tzinfo=BD_TZ)
        except ValueError:
            continue
    raise ValueError(f"Invalid date/time format: {expiry_str}")


def find_device_record(android_id):
    """Find the Android ID under any configured user."""
    target = str(android_id).strip().lower()
    matches = []

    for username, user_data in ALLOWED_USERS.items():
        if not isinstance(user_data, dict):
            continue
        devices = user_data.get("devices", [])
        if not isinstance(devices, list):
            continue

        for device in devices:
            if not isinstance(device, dict):
                continue
            saved_id = str(device.get("device_id", "")).strip().lower()
            if saved_id and saved_id == target:
                matches.append((username, user_data, device))

    if len(matches) > 1:
        raise ValueError("This Android ID is assigned to more than one user.")
    return matches[0] if matches else None


def deny_access(android_id, title="Access Denied", message=None):
    copy_android_id(android_id)
    if message is None:
        message = f"Android id: {android_id}\n{CONTACT_INFO}"
    print(message)
    show_native_alert(title, message)
    time.sleep(0.3)
    open_external_url(CHANNEL_URL)
    return False


def verify_subscription():
    try:
        android_id = get_android_id()
    except Exception as exc:
        msg = f"Unable to read Android ID: {exc}"
        print(msg)
        show_native_alert("Device Error", msg)
        return False

    now_bd = None

    # 1. Master Trial check first. It is global and is not inside ALLOWED_USERS.
    master_key_enabled = bool(str(MASTER_KEY).strip() and str(MASTER_EXPIRY).strip())
    if master_key_enabled:
        now_bd = get_online_bd_datetime()
        if now_bd is None:
            msg = "Internet connection required to verify online date and time."
            print(msg)
            show_native_alert("Connection Error", msg)
            return False

        try:
            master_expiry_dt = parse_expiry_datetime(MASTER_EXPIRY)
        except ValueError as exc:
            msg = f"Master expiry configuration error: {exc}"
            print(msg)
            show_native_alert("Configuration Error", msg)
            return False

        if now_bd <= master_expiry_dt:
            formatted_expiry = master_expiry_dt.strftime("%Y-%m-%d %I:%M %p (BD)")
            msg = (
                "Trial On\n"
                f"Android Id: {android_id}\n"
                f"Date, time: {formatted_expiry}"
            )
            print(msg)
            show_native_alert("Trial On", msg)
            return True
        # Master expiry passed: continue to the normal user/device check.

    # 2. Find this Android ID in any user's device list.
    try:
        matched = find_device_record(android_id)
    except ValueError as exc:
        msg = str(exc)
        print(msg)
        show_native_alert("Database Error", msg)
        return False

    if not matched:
        return deny_access(android_id)

    username, user_data, device_data = matched

    # 3. Verify online BD time for normal subscription checks.
    if now_bd is None:
        now_bd = get_online_bd_datetime()
        if now_bd is None:
            msg = "Internet connection required to verify online date and time."
            print(msg)
            show_native_alert("Connection Error", msg)
            return False

    # 4. Check the user's overall expiry.
    try:
        user_expiry_str = user_data.get("expiry", "")
        user_expiry_dt = parse_expiry_datetime(user_expiry_str)
    except Exception as exc:
        msg = f"User expiry configuration error for {username}: {exc}"
        print(msg)
        show_native_alert("Configuration Error", msg)
        return False

    if now_bd > user_expiry_dt:
        msg = (
            f"User subscription is over.\n"
            f"User: {username}\n"
            f"Android id: {android_id}\n{CONTACT_INFO}"
        )
        return deny_access(android_id, "Subscription Expired", msg)

    # 5. Check this device's own expiry date and time.
    device_date = str(device_data.get("date", "")).strip()
    device_time = str(device_data.get("time", "")).strip()
    device_expiry_str = (device_date + " " + device_time).strip()

    try:
        device_expiry_dt = parse_expiry_datetime(device_expiry_str)
    except Exception as exc:
        msg = f"Device expiry configuration error: {exc}"
        print(msg)
        show_native_alert("Configuration Error", msg)
        return False

    if now_bd > device_expiry_dt:
        msg = (
            f"Date is over.\n"
            f"User: {username}\n"
            f"Android id: {android_id}\n{CONTACT_INFO}"
        )
        return deny_access(android_id, "Subscription Expired", msg)

    # 6. Both user expiry and device expiry passed.
    effective_expiry = min(user_expiry_dt, device_expiry_dt)
    formatted_expiry = effective_expiry.strftime("%Y-%m-%d %I:%M %p (BD)")
    display_name = str(device_data.get("name", "")).strip()
    msg = (
        "Subscription On\n"
        f"User: {username}\n"
        f"Android Id: {android_id}\n"
        f"Date, time: {formatted_expiry}"
    )
    if display_name:
        msg += f"\nName: {display_name}"

    print(msg)
    show_native_alert("Subscription On", msg)
    return True


if verify_subscription():
    # Next automation steps can be added here later.
    pass
