# -*- coding: utf-8 -*-
"""NexaAura: original subscription verification + GitHub device manager.

RUN_MODE = "MANAGER": opens the native GUI (login, SAVE, SEE, DELETE).
RUN_MODE = "VERIFY": runs the original subscription gate against GitHub records.

The original Master Trial -> Android ID -> expiry -> Access Denied flow is retained.
A GitHub token embedded in a client script can be extracted; this is a private test
prototype only, not secure production authentication.
"""

import ast
import base64
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

from java import jclass, dynamic_proxy

try:
    import nexa
except Exception:
    nexa = None

# ==========================================================
# EDIT ONLY THIS SECTION
# The repository details below match the repository shown in your screenshot.
# Create device_records.py in this repository before running this script.
# Token permission: Fine-grained token, this repository only,
# Contents: Read and write.
# ==========================================================
GITHUB_OWNER = "sowrovray37771-glitch"
GITHUB_REPO = "AdminAccess"
GITHUB_BRANCH = "main"
GITHUB_FILE_PATH = "device_records.py"
# The value is entered at runtime in the GUI field labelled "Admin Id".
# It is held in memory only and is not written to disk or to GitHub.
_SESSION_ADMIN_ID = ""

# Choose one: "MANAGER" opens the user/device GUI; "VERIFY" runs the old
# subscription check for the current Android ID.
RUN_MODE = "MANAGER"

APP_TITLE = "NexaAura Device Manager"
CHANNEL_URL = "https://t.me/auranumberbot"
CONTACT_INFO = (
    "AURA FAMILY\n"
    "Telegram: @NexaSupport134\n"
    "Telegram: @FACEBOOK983\n"
    "Channel: https://t.me/auranumberbot\n"
    "Group: https://t.me/FBID1M"
)

BD_TZ = timezone(timedelta(hours=6))

# Theme
COLOR_BG = "#0F172A"
COLOR_CARD = "#1E293B"
COLOR_INPUT = "#263449"
COLOR_BLUE = "#2563EB"
COLOR_GREEN = "#10B981"
COLOR_RED = "#EF4444"
COLOR_TEXT = "#F8FAFC"
COLOR_MUTED = "#94A3B8"
COLOR_YELLOW = "#FBBF24"


# ==========================================================
# ANDROID / NATIVE GUI HELPERS
# ==========================================================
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
                activity = ref.get()
                if activity is not None:
                    return activity
        except Exception:
            pass

        # Fallback used by the supplied NexaAura GUI example.
        Modifier = jclass("java.lang.reflect.Modifier")
        WeakReference = jclass("java.lang.ref.WeakReference")
        Activity = jclass("android.app.Activity")
        for field in bridge_cls.getDeclaredFields():
            try:
                if not Modifier.isStatic(field.getModifiers()):
                    continue
                field.setAccessible(True)
                value = field.get(None)
                if value is None:
                    continue
                if isinstance(value, WeakReference):
                    value = value.get()
                if value is not None and isinstance(value, Activity):
                    return value
            except Exception:
                continue
    except Exception:
        pass
    return None


def dp(activity, value):
    density = float(activity.getResources().getDisplayMetrics().density)
    return int(round(value * density))


def make_background(activity, color, radius=12, stroke=None):
    Color = jclass("android.graphics.Color")
    GradientDrawable = jclass("android.graphics.drawable.GradientDrawable")
    drawable = GradientDrawable()
    drawable.setColor(Color.parseColor(color))
    drawable.setCornerRadius(float(dp(activity, radius)))
    if stroke:
        drawable.setStroke(dp(activity, 1), Color.parseColor(stroke))
    return drawable


def show_toast(message):
    activity = get_main_activity()
    if activity is None:
        print(str(message))
        return
    Toast = jclass("android.widget.Toast")
    Runnable = jclass("java.lang.Runnable")

    class ToastRunnable(dynamic_proxy(Runnable)):
        def __init__(self):
            super().__init__()

        def run(self):
            try:
                Toast.makeText(activity, str(message), Toast.LENGTH_LONG).show()
            except Exception:
                pass

    activity.runOnUiThread(ToastRunnable())


def show_alert(title, message):
    activity = get_main_activity()
    if activity is None:
        print("{}: {}".format(title, message))
        try:
            if nexa is not None:
                nexa.gui.alert(str(title), str(message))
        except Exception:
            pass
        return
    Builder = jclass("android.app.AlertDialog$Builder")
    Runnable = jclass("java.lang.Runnable")
    done = threading.Event()

    class AlertRunnable(dynamic_proxy(Runnable)):
        def __init__(self):
            super().__init__()

        def run(self):
            try:
                if not activity.isFinishing():
                    Builder(activity).setTitle(str(title)).setMessage(
                        str(message)
                    ).setPositiveButton("OK", None).show()
            except Exception as exc:
                print("Alert error:", exc)
            finally:
                done.set()

    activity.runOnUiThread(AlertRunnable())
    done.wait(3.0)


def get_android_id():
    context = get_android_context()
    Secure = jclass("android.provider.Settings$Secure")
    value = Secure.getString(context.getContentResolver(), Secure.ANDROID_ID)
    return str(value).strip() if value is not None else ""


def copy_android_id(value):
    try:
        if nexa is not None:
            nexa.app.copy(str(value), "Android ID")
            show_toast("Android ID copied")
            return
    except Exception:
        pass
    try:
        context = get_android_context()
        ClipboardManager = jclass("android.content.ClipboardManager")
        ClipData = jclass("android.content.ClipData")
        clipboard = context.getSystemService("clipboard")
        clipboard.setPrimaryClip(ClipData.newPlainText("Android ID", str(value)))
        show_toast("Android ID copied")
    except Exception as exc:
        print("Clipboard error:", exc)


def open_external_url(url):
    try:
        context = get_android_context()
        Intent = jclass("android.content.Intent")
        Uri = jclass("android.net.Uri")
        intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        context.startActivity(intent)
    except Exception as exc:
        print("Could not open link:", exc)


# ==========================================================
# ONLINE TIME / EXPIRY HELPERS (BD UTC+6)
# ==========================================================
def get_online_bd_datetime():
    endpoints = [
        "https://www.google.com/generate_204",
        "https://www.cloudflare.com",
        "https://1.1.1.1",
        "https://www.microsoft.com",
    ]
    for url in endpoints:
        try:
            request = urllib.request.Request(
                url,
                method="HEAD",
                headers={"User-Agent": "Mozilla/5.0 NexaAura"},
            )
            with urllib.request.urlopen(request, timeout=10) as response:
                date_header = response.headers.get("Date")
            if date_header:
                dt = parsedate_to_datetime(date_header)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(BD_TZ)
        except urllib.error.HTTPError as exc:
            try:
                date_header = exc.headers.get("Date") if exc.headers else None
                if date_header:
                    dt = parsedate_to_datetime(date_header)
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    return dt.astimezone(BD_TZ)
            except Exception:
                pass
        except Exception:
            continue
    return None


def parse_expiry_datetime(value):
    cleaned = " ".join(str(value).strip().upper().split())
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
    raise ValueError("Invalid date/time format: {}".format(value))


def parse_device_datetime(date_value, time_value):
    date_text = str(date_value).strip()
    time_text = " ".join(str(time_value).strip().upper().split())
    date_formats = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y")
    parsed_date = None
    for fmt in date_formats:
        try:
            parsed_date = datetime.strptime(date_text, fmt).date()
            break
        except ValueError:
            continue
    if parsed_date is None:
        raise ValueError("Date format must be YYYY-MM-DD.")

    time_formats = ("%I:%M:%S %p", "%I:%M %p", "%H:%M:%S", "%H:%M")
    parsed_time = None
    for fmt in time_formats:
        try:
            parsed_time = datetime.strptime(time_text, fmt).time()
            break
        except ValueError:
            continue
    if parsed_time is None:
        raise ValueError("Time must be HH:MM or HH:MM AM/PM.")

    dt = datetime(
        parsed_date.year,
        parsed_date.month,
        parsed_date.day,
        parsed_time.hour,
        parsed_time.minute,
        parsed_time.second,
        tzinfo=BD_TZ,
    )
    return dt, parsed_date.strftime("%Y-%m-%d"), dt.strftime("%I:%M %p")


def user_is_active(user_config, now_bd):
    expiry = parse_expiry_datetime(user_config.get("expiry", ""))
    return now_bd <= expiry, expiry


def record_is_active(record, now_bd):
    dt, _, _ = parse_device_datetime(record.get("date", ""), record.get("time", ""))
    return now_bd <= dt


# ==========================================================
# GITHUB CONTENTS API + PYTHON DATA FILE
# ==========================================================
def github_config_check():
    if not GITHUB_OWNER or not GITHUB_REPO:
        raise RuntimeError("Set GITHUB_OWNER and GITHUB_REPO.")
    if not _SESSION_ADMIN_ID or not _SESSION_ADMIN_ID.strip():
        raise RuntimeError('Login screen-এর "Admin Id" ঘরে GitHub Fine-grained token দিতে হবে।')


def github_file_api_url(include_ref=True):
    owner = urllib.parse.quote(GITHUB_OWNER, safe="")
    repo = urllib.parse.quote(GITHUB_REPO, safe="")
    path = urllib.parse.quote(GITHUB_FILE_PATH, safe="/")
    branch = urllib.parse.quote(GITHUB_BRANCH, safe="")
    base_url = "https://api.github.com/repos/{}/{}/contents/{}".format(owner, repo, path)
    return base_url + ("?ref=" + branch if include_ref else "")


class GitHubApiError(RuntimeError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def github_request(method, payload=None):
    github_config_check()
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + _SESSION_ADMIN_ID.strip(),
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "NexaAura-Device-Manager/2.0",
    }
    body = None
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    request = urllib.request.Request(
        github_file_api_url(include_ref=(method == "GET")),
        data=body, headers=headers, method=method
    )
    try:
        with urllib.request.urlopen(request, timeout=35) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        raise GitHubApiError(
            exc.code, "GitHub API HTTP {}: {}".format(exc.code, detail[:700])
        )
    except Exception as exc:
        raise RuntimeError("GitHub connection error: {}".format(exc))


def parse_github_python_file(source):
    """Read only literal assignments; never exec remote Python code."""
    tree = ast.parse(source)
    result = {}
    wanted = {"MASTER_KEY", "MASTER_EXPIRY", "ALLOWED_USERS", "DEVICE_RECORDS"}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in wanted:
                    result[target.id] = ast.literal_eval(node.value)
    required = {"MASTER_KEY", "MASTER_EXPIRY", "ALLOWED_USERS", "DEVICE_RECORDS"}
    missing = required - set(result)
    if missing:
        raise RuntimeError(
            "GitHub file-এ এই variable নেই: {}".format(", ".join(sorted(missing)))
        )
    if not isinstance(result["ALLOWED_USERS"], dict):
        raise RuntimeError("ALLOWED_USERS অবশ্যই dictionary হতে হবে।")
    if not isinstance(result["DEVICE_RECORDS"], list):
        raise RuntimeError("DEVICE_RECORDS অবশ্যই list হতে হবে।")
    return result


def render_github_python_file(data):
    import pprint
    return (
        "# -*- coding: utf-8 -*-\n"
        "# NexaAura database. Admin edits config; Aura updates DEVICE_RECORDS.\n\n"
        "MASTER_KEY = " + pprint.pformat(data["MASTER_KEY"]) + "\n"
        "MASTER_EXPIRY = " + pprint.pformat(data["MASTER_EXPIRY"]) + "\n\n"
        "ALLOWED_USERS = " + pprint.pformat(data["ALLOWED_USERS"], width=100, sort_dicts=False) + "\n\n"
        "DEVICE_RECORDS = " + pprint.pformat(data["DEVICE_RECORDS"], width=100, sort_dicts=False) + "\n"
    )


def github_load_data():
    response = github_request("GET")
    encoded = response.get("content", "")
    if not encoded:
        raise RuntimeError("GitHub file খালি বা 1 MB-এর বেশি।")
    source = base64.b64decode(encoded).decode("utf-8")
    data = parse_github_python_file(source)
    return data, response.get("sha")


def github_mutate_data(mutator, commit_message):
    """Fetch fresh SHA, mutate, commit. Retry SHA conflicts up to 3 times."""
    last_error = None
    for attempt in range(3):
        data, sha = github_load_data()
        result = mutator(data)
        source = render_github_python_file(data)
        payload = {
            "message": commit_message,
            "content": base64.b64encode(source.encode("utf-8")).decode("ascii"),
            "branch": GITHUB_BRANCH,
            "sha": sha,
        }
        try:
            github_request("PUT", payload)
            return result
        except GitHubApiError as exc:
            last_error = exc
            if exc.status in (409, 422) and attempt < 2:
                continue
            raise
    raise RuntimeError("GitHub update failed: {}".format(last_error))


def find_user_config(data, username):
    wanted = str(username).strip().casefold()
    for stored_name, config in data["ALLOWED_USERS"].items():
        if str(stored_name).strip().casefold() == wanted:
            return stored_name, config
    return None, None


def user_stable_id(user_name, config):
    # Keep user_id unchanged if Admin renames the visible/login User Name.
    return str(config.get("user_id", user_name)).strip()


def find_user_by_stable_id(data, stable_id):
    wanted = str(stable_id).strip().casefold()
    for stored_name, config in data["ALLOWED_USERS"].items():
        current_id = user_stable_id(stored_name, config).casefold()
        if current_id == wanted:
            return stored_name, config
    return None, None


def find_record_owner_config(data, record):
    stable_id = str(record.get("owner_id", "")).strip()
    if stable_id:
        found = find_user_by_stable_id(data, stable_id)
        if found[0]:
            return found
    return find_user_config(data, record.get("owner", ""))


def owner_records(data, username):
    stored_name, config = find_user_config(data, username)
    if not stored_name:
        return []
    stable_id = user_stable_id(stored_name, config).casefold()
    wanted_name = str(stored_name).strip().casefold()
    output = []
    for record in data["DEVICE_RECORDS"]:
        record_id = str(record.get("owner_id", "")).strip().casefold()
        record_name = str(record.get("owner", "")).strip().casefold()
        if (record_id and record_id == stable_id) or (not record_id and record_name == wanted_name):
            output.append(record)
    return output


def verify_global_trial(data, now_bd):
    """Return True only while the separately configured global Master Trial is active."""
    master_key = str(data.get("MASTER_KEY", "")).strip()
    master_expiry = str(data.get("MASTER_EXPIRY", "")).strip()
    if not master_key or not master_expiry:
        return False, None
    expiry = parse_expiry_datetime(master_expiry)
    return now_bd <= expiry, expiry


def find_android_device_record(data, android_id):
    wanted = str(android_id).strip().casefold()
    matches = [
        record for record in data["DEVICE_RECORDS"]
        if str(record.get("device_id", "")).strip().casefold() == wanted
    ]
    if len(matches) > 1:
        raise RuntimeError("This Android ID appears more than once in GitHub records. Admin must fix it.")
    return matches[0] if matches else None


def require_online_time():
    now_bd = get_online_bd_datetime()
    if now_bd is None:
        raise RuntimeError("Internet connection required to verify online date and time.")
    return now_bd


def ensure_user_active(data, username):
    now_bd = require_online_time()
    name, config = find_user_config(data, username)
    if not name:
        raise RuntimeError("User not found.")
    active, expiry = user_is_active(config, now_bd)
    if not active:
        raise RuntimeError(
            "User subscription expired: {} (BD time).".format(
                expiry.strftime("%Y-%m-%d %I:%M %p")
            )
        )
    return name, config, now_bd


def github_upsert_record(username, device_id, date_value, time_value, note):
    def mutate(data):
        user_name, config = find_user_config(data, username)
        if not user_name:
            raise RuntimeError("User no longer exists in ALLOWED_USERS.")
        now_bd = require_online_time()
        active, expiry = user_is_active(config, now_bd)
        if not active:
            raise RuntimeError("User expiry passed: {}".format(expiry.strftime("%Y-%m-%d %I:%M %p")))

        records = data["DEVICE_RECORDS"]
        owner_key = user_name.casefold()
        stable_owner_id = user_stable_id(user_name, config).casefold()
        target_id = device_id.strip().casefold()
        existing = None
        for record in records:
            stored_id = str(record.get("device_id", "")).strip().casefold()
            stored_owner = str(record.get("owner", "")).strip().casefold()
            stored_owner_id = str(record.get("owner_id", "")).strip().casefold()
            same_owner = (
                (stored_owner_id and stored_owner_id == stable_owner_id)
                or (not stored_owner_id and stored_owner == owner_key)
            )
            if stored_id == target_id:
                if same_owner:
                    existing = record
                else:
                    raise RuntimeError(
                        "This Device ID is already assigned to another User. Contact Admin."
                    )
                break

        if existing is None:
            count = len(owner_records(data, user_name))
            limit = int(config.get("total_devices", 0))
            if limit <= 0:
                raise RuntimeError("এই User-এর device limit সেট করা নেই।")
            if count >= limit:
                raise RuntimeError(
                    "Device limit reached: {}/{}. Delete one device to free a slot.".format(count, limit)
                )
            records.append({
                "owner": user_name,
                "owner_id": user_stable_id(user_name, config),
                "device_id": device_id.strip(),
                "date": date_value,
                "time": time_value,
                "name": note.strip(),
            })
            return "added", len(owner_records(data, user_name))

        existing["owner"] = user_name
        existing["owner_id"] = user_stable_id(user_name, config)
        existing["device_id"] = device_id.strip()
        existing["date"] = date_value
        existing["time"] = time_value
        existing["name"] = note.strip()
        return "updated", len(owner_records(data, user_name))

    return github_mutate_data(mutate, "NexaAura: save/update device {}".format(device_id.strip()))


def github_delete_record(username, device_id):
    def mutate(data):
        user_name, config = find_user_config(data, username)
        if not user_name:
            raise RuntimeError("User no longer exists in ALLOWED_USERS.")
        now_bd = require_online_time()
        active, expiry = user_is_active(config, now_bd)
        if not active:
            raise RuntimeError("User expiry passed: {}".format(expiry.strftime("%Y-%m-%d %I:%M %p")))
        before = len(data["DEVICE_RECORDS"])
        wanted_owner = user_name.casefold()
        wanted_owner_id = user_stable_id(user_name, config).casefold()
        wanted_id = device_id.strip().casefold()
        data["DEVICE_RECORDS"] = [
            record for record in data["DEVICE_RECORDS"]
            if not (
                (
                    str(record.get("owner_id", "")).strip().casefold() == wanted_owner_id
                    or (
                        not str(record.get("owner_id", "")).strip()
                        and str(record.get("owner", "")).strip().casefold() == wanted_owner
                    )
                )
                and str(record.get("device_id", "")).strip().casefold() == wanted_id
            )
        ]
        removed = before - len(data["DEVICE_RECORDS"])
        if not removed:
            raise RuntimeError("Selected device was not found. Refresh SEE and try again.")
        return len(owner_records(data, user_name))

    return github_mutate_data(mutate, "NexaAura: delete device {}".format(device_id))


# ==========================================================
# NATIVE DIALOG BUILDERS
# Each dialog returns a small result; network work runs off the UI thread.
# ==========================================================
def _wait_dialog(done, result):
    while not done.is_set():
        done.wait(0.2)
    if result.get("error"):
        raise RuntimeError(result["error"])


def _style_button(activity, button, color, text_color=COLOR_TEXT):
    Color = jclass("android.graphics.Color")
    Typeface = jclass("android.graphics.Typeface")
    button.setAllCaps(False)
    button.setTextColor(Color.parseColor(text_color))
    button.setTypeface(Typeface.DEFAULT_BOLD)
    button.setTextSize(14.0)
    button.setBackground(make_background(activity, color, 12))
    button.setPadding(dp(activity, 10), dp(activity, 10), dp(activity, 10), dp(activity, 10))


def show_login_dialog():
    """Ask for Admin Id (GitHub token) and the User's password-like name."""
    activity = get_main_activity()
    if activity is None:
        raise RuntimeError("Aura MainActivity is not available.")

    Builder = jclass("android.app.AlertDialog$Builder")
    LinearLayout = jclass("android.widget.LinearLayout")
    LayoutParams = jclass("android.widget.LinearLayout$LayoutParams")
    TextView = jclass("android.widget.TextView")
    EditText = jclass("android.widget.EditText")
    Button = jclass("android.widget.Button")
    Color = jclass("android.graphics.Color")
    Gravity = jclass("android.view.Gravity")
    Typeface = jclass("android.graphics.Typeface")
    InputType = jclass("android.text.InputType")
    OnClickListener = jclass("android.view.View$OnClickListener")
    OnCancelListener = jclass("android.content.DialogInterface$OnCancelListener")
    Runnable = jclass("java.lang.Runnable")
    ColorDrawable = jclass("android.graphics.drawable.ColorDrawable")

    done = threading.Event()
    result = {"admin_id": None, "password": None, "error": None}
    proxies = []

    class BuildRunnable(dynamic_proxy(Runnable)):
        def __init__(self):
            super().__init__()

        def run(self):
            try:
                root = LinearLayout(activity)
                root.setOrientation(LinearLayout.VERTICAL)
                root.setPadding(dp(activity, 20), dp(activity, 18), dp(activity, 20), dp(activity, 16))
                root.setBackground(make_background(activity, COLOR_BG, 18, "#334155"))

                title = TextView(activity)
                title.setText(APP_TITLE)
                title.setTextColor(Color.parseColor(COLOR_TEXT))
                title.setTextSize(21.0)
                title.setTypeface(Typeface.DEFAULT_BOLD)
                title.setGravity(Gravity.CENTER)
                root.addView(title, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT))

                subtitle = TextView(activity)
                subtitle.setText("Enter Admin Id and your assigned Password")
                subtitle.setTextColor(Color.parseColor(COLOR_MUTED))
                subtitle.setTextSize(13.0)
                subtitle.setGravity(Gravity.CENTER)
                sub_lp = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT)
                sub_lp.setMargins(0, dp(activity, 8), 0, dp(activity, 16))
                root.addView(subtitle, sub_lp)

                def add_secret_field(label_text, hint_text):
                    label = TextView(activity)
                    label.setText(label_text)
                    label.setTextColor(Color.parseColor(COLOR_TEXT))
                    label.setTextSize(13.0)
                    label.setTypeface(Typeface.DEFAULT_BOLD)
                    label_lp = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT)
                    label_lp.setMargins(0, dp(activity, 7), 0, dp(activity, 5))
                    root.addView(label, label_lp)

                    field = EditText(activity)
                    field.setSingleLine(True)
                    field.setHint(hint_text)
                    field.setTextColor(Color.parseColor(COLOR_TEXT))
                    field.setHintTextColor(Color.parseColor(COLOR_MUTED))
                    field.setTextSize(15.0)
                    field.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD)
                    field.setPadding(dp(activity, 13), dp(activity, 11), dp(activity, 13), dp(activity, 11))
                    field.setBackground(make_background(activity, COLOR_INPUT, 10, "#475569"))
                    root.addView(field, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT))
                    return field

                admin_field = add_secret_field("Admin Id", "Enter Admin Id")
                password_field = add_secret_field("Password", "Enter your assigned Password")

                row = LinearLayout(activity)
                row.setOrientation(LinearLayout.HORIZONTAL)
                row_lp = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT)
                row_lp.setMargins(0, dp(activity, 16), 0, 0)
                root.addView(row, row_lp)

                login = Button(activity)
                login.setText("LOGIN")
                _style_button(activity, login, COLOR_BLUE)
                row.addView(login, LayoutParams(0, LayoutParams.WRAP_CONTENT, 1.0))

                cancel = Button(activity)
                cancel.setText("CLOSE")
                _style_button(activity, cancel, "#475569")
                cancel_lp = LayoutParams(0, LayoutParams.WRAP_CONTENT, 1.0)
                cancel_lp.setMargins(dp(activity, 8), 0, 0, 0)
                row.addView(cancel, cancel_lp)

                state = {"dialog": None}

                class LoginListener(dynamic_proxy(OnClickListener)):
                    def __init__(self):
                        super().__init__()

                    def onClick(self, view):
                        admin_value = str(admin_field.getText().toString()).strip()
                        password_value = str(password_field.getText().toString()).strip()
                        if not admin_value:
                            admin_field.setError("Admin Id is required")
                            return
                        if not password_value:
                            password_field.setError("Password is required")
                            return
                        result["admin_id"] = admin_value
                        result["password"] = password_value
                        if state["dialog"] is not None:
                            state["dialog"].dismiss()
                        done.set()

                class CancelListener(dynamic_proxy(OnClickListener)):
                    def __init__(self):
                        super().__init__()

                    def onClick(self, view):
                        result["admin_id"] = None
                        result["password"] = None
                        if state["dialog"] is not None:
                            state["dialog"].dismiss()
                        done.set()

                class CancelDialogListener(dynamic_proxy(OnCancelListener)):
                    def __init__(self):
                        super().__init__()

                    def onCancel(self, dialog):
                        done.set()

                l1 = LoginListener()
                l2 = CancelListener()
                l3 = CancelDialogListener()
                proxies.extend([l1, l2, l3])
                login.setOnClickListener(l1)
                cancel.setOnClickListener(l2)

                builder = Builder(activity)
                builder.setView(root)
                builder.setCancelable(True)
                builder.setOnCancelListener(l3)
                dialog = builder.create()
                state["dialog"] = dialog
                dialog.show()
                try:
                    window = dialog.getWindow()
                    if window is not None:
                        window.setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))
                except Exception:
                    pass
            except Exception as exc:
                result["error"] = str(exc)
                done.set()

    activity.runOnUiThread(BuildRunnable())
    _wait_dialog(done, result)
    return result


def show_admin_id_dialog():
    """For VERIFY mode: ask only for Admin Id; Android ID is checked separately."""
    activity = get_main_activity()
    if activity is None:
        raise RuntimeError("Aura MainActivity is not available.")

    Builder = jclass("android.app.AlertDialog$Builder")
    LinearLayout = jclass("android.widget.LinearLayout")
    LayoutParams = jclass("android.widget.LinearLayout$LayoutParams")
    TextView = jclass("android.widget.TextView")
    EditText = jclass("android.widget.EditText")
    Button = jclass("android.widget.Button")
    Color = jclass("android.graphics.Color")
    Typeface = jclass("android.graphics.Typeface")
    InputType = jclass("android.text.InputType")
    OnClickListener = jclass("android.view.View$OnClickListener")
    OnCancelListener = jclass("android.content.DialogInterface$OnCancelListener")
    Runnable = jclass("java.lang.Runnable")

    done = threading.Event()
    result = {"admin_id": None, "error": None}
    refs = []

    class BuildRunnable(dynamic_proxy(Runnable)):
        def __init__(self):
            super().__init__()

        def run(self):
            try:
                root = LinearLayout(activity)
                root.setOrientation(LinearLayout.VERTICAL)
                root.setPadding(dp(activity, 20), dp(activity, 18), dp(activity, 20), dp(activity, 16))
                root.setBackground(make_background(activity, COLOR_BG, 18, "#334155"))

                title = TextView(activity)
                title.setText(APP_TITLE)
                title.setTextColor(Color.parseColor(COLOR_TEXT))
                title.setTextSize(20.0)
                title.setTypeface(Typeface.DEFAULT_BOLD)
                root.addView(title, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT))

                label = TextView(activity)
                label.setText("Admin Id")
                label.setTextColor(Color.parseColor(COLOR_TEXT))
                label.setTextSize(13.0)
                label.setTypeface(Typeface.DEFAULT_BOLD)
                label_lp = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT)
                label_lp.setMargins(0, dp(activity, 12), 0, dp(activity, 5))
                root.addView(label, label_lp)

                field = EditText(activity)
                field.setSingleLine(True)
                field.setHint("Enter Admin Id")
                field.setTextColor(Color.parseColor(COLOR_TEXT))
                field.setHintTextColor(Color.parseColor(COLOR_MUTED))
                field.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD)
                field.setPadding(dp(activity, 13), dp(activity, 11), dp(activity, 13), dp(activity, 11))
                field.setBackground(make_background(activity, COLOR_INPUT, 10, "#475569"))
                root.addView(field, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT))

                row = LinearLayout(activity)
                row.setOrientation(LinearLayout.HORIZONTAL)
                row_lp = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT)
                row_lp.setMargins(0, dp(activity, 14), 0, 0)
                root.addView(row, row_lp)

                go = Button(activity)
                go.setText("CONTINUE")
                _style_button(activity, go, COLOR_BLUE)
                row.addView(go, LayoutParams(0, LayoutParams.WRAP_CONTENT, 1.0))

                close = Button(activity)
                close.setText("CLOSE")
                _style_button(activity, close, "#475569")
                close_lp = LayoutParams(0, LayoutParams.WRAP_CONTENT, 1.0)
                close_lp.setMargins(dp(activity, 8), 0, 0, 0)
                row.addView(close, close_lp)

                state = {"dialog": None}

                class GoListener(dynamic_proxy(OnClickListener)):
                    def __init__(self):
                        super().__init__()

                    def onClick(self, view):
                        value = str(field.getText().toString()).strip()
                        if not value:
                            field.setError("Admin Id is required")
                            return
                        result["admin_id"] = value
                        if state["dialog"] is not None:
                            state["dialog"].dismiss()
                        done.set()

                class CloseListener(dynamic_proxy(OnClickListener)):
                    def __init__(self):
                        super().__init__()

                    def onClick(self, view):
                        done.set()
                        if state["dialog"] is not None:
                            state["dialog"].dismiss()

                class CancelListener(dynamic_proxy(OnCancelListener)):
                    def __init__(self):
                        super().__init__()

                    def onCancel(self, dialog):
                        done.set()

                listeners = [GoListener(), CloseListener(), CancelListener()]
                refs.extend(listeners)
                go.setOnClickListener(listeners[0])
                close.setOnClickListener(listeners[1])

                builder = Builder(activity)
                builder.setView(root)
                builder.setCancelable(True)
                builder.setOnCancelListener(listeners[2])
                dialog = builder.create()
                state["dialog"] = dialog
                dialog.show()
            except Exception as exc:
                result["error"] = str(exc)
                done.set()

    activity.runOnUiThread(BuildRunnable())
    _wait_dialog(done, result)
    return result["admin_id"]


def show_input_dialog(username, user_config, records):
    activity = get_main_activity()
    if activity is None:
        raise RuntimeError("Aura MainActivity is not available.")

    Builder = jclass("android.app.AlertDialog$Builder")
    LinearLayout = jclass("android.widget.LinearLayout")
    LayoutParams = jclass("android.widget.LinearLayout$LayoutParams")
    TextView = jclass("android.widget.TextView")
    EditText = jclass("android.widget.EditText")
    Button = jclass("android.widget.Button")
    Color = jclass("android.graphics.Color")
    Gravity = jclass("android.view.Gravity")
    Typeface = jclass("android.graphics.Typeface")
    OnClickListener = jclass("android.view.View$OnClickListener")
    OnCancelListener = jclass("android.content.DialogInterface$OnCancelListener")
    Runnable = jclass("java.lang.Runnable")
    ColorDrawable = jclass("android.graphics.drawable.ColorDrawable")

    done = threading.Event()
    result = {"action": "logout", "device_id": "", "date": "", "time": "", "name": "", "error": None}
    proxies = []

    class BuildRunnable(dynamic_proxy(Runnable)):
        def __init__(self):
            super().__init__()

        def run(self):
            try:
                root = LinearLayout(activity)
                root.setOrientation(LinearLayout.VERTICAL)
                root.setPadding(dp(activity, 18), dp(activity, 16), dp(activity, 18), dp(activity, 16))
                root.setBackground(make_background(activity, COLOR_BG, 18, "#334155"))

                header = LinearLayout(activity)
                header.setOrientation(LinearLayout.HORIZONTAL)
                header.setGravity(Gravity.CENTER_VERTICAL)
                root.addView(header, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT))

                title = TextView(activity)
                title.setText("NexaAura Device Manager")
                title.setTextColor(Color.parseColor(COLOR_TEXT))
                title.setTextSize(18.0)
                title.setTypeface(Typeface.DEFAULT_BOLD)
                header.addView(title, LayoutParams(0, LayoutParams.WRAP_CONTENT, 1.0))

                limit = max(0, int(user_config.get("total_devices", 0)))
                count = len(records)
                badge = TextView(activity)
                badge.setText("{}/{} Devices".format(count, limit))
                badge.setTextColor(Color.parseColor(COLOR_TEXT))
                badge.setTextSize(12.0)
                badge.setTypeface(Typeface.DEFAULT_BOLD)
                badge.setPadding(dp(activity, 9), dp(activity, 6), dp(activity, 9), dp(activity, 6))
                badge.setBackground(make_background(activity, "#334155", 20))
                header.addView(badge, LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT))

                info = TextView(activity)
                expiry = parse_expiry_datetime(user_config.get("expiry", ""))
                info.setText("User: {}\nUser Expiry: {} (BD)".format(
                    username, expiry.strftime("%Y-%m-%d · %I:%M %p")
                ))
                info.setTextColor(Color.parseColor(COLOR_MUTED))
                info.setTextSize(12.5)
                info_lp = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT)
                info_lp.setMargins(0, dp(activity, 7), 0, dp(activity, 12))
                root.addView(info, info_lp)

                def add_field(label_text, hint_text):
                    label = TextView(activity)
                    label.setText(label_text)
                    label.setTextColor(Color.parseColor(COLOR_TEXT))
                    label.setTextSize(12.5)
                    label.setTypeface(Typeface.DEFAULT_BOLD)
                    label_lp = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT)
                    label_lp.setMargins(0, dp(activity, 5), 0, dp(activity, 4))
                    root.addView(label, label_lp)

                    field = EditText(activity)
                    field.setSingleLine(True)
                    field.setHint(hint_text)
                    field.setTextColor(Color.parseColor(COLOR_TEXT))
                    field.setHintTextColor(Color.parseColor(COLOR_MUTED))
                    field.setTextSize(14.0)
                    field.setPadding(dp(activity, 12), dp(activity, 9), dp(activity, 12), dp(activity, 9))
                    field.setBackground(make_background(activity, COLOR_INPUT, 10, "#475569"))
                    root.addView(field, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT))
                    return field

                device_field = add_field("Device ID", "Enter Android Device ID")
                date_field = add_field("Date", "YYYY-MM-DD")
                time_field = add_field("Time", "HH:MM AM/PM or 24-hour")
                name_field = add_field("Name (Comment)", "Optional: Samsung S23")

                button_row = LinearLayout(activity)
                button_row.setOrientation(LinearLayout.HORIZONTAL)
                row_lp = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT)
                row_lp.setMargins(0, dp(activity, 15), 0, 0)
                root.addView(button_row, row_lp)

                save_btn = Button(activity)
                save_btn.setText("SAVE")
                _style_button(activity, save_btn, COLOR_GREEN, "#06281E")
                button_row.addView(save_btn, LayoutParams(0, LayoutParams.WRAP_CONTENT, 1.0))

                see_btn = Button(activity)
                see_btn.setText("SEE")
                _style_button(activity, see_btn, COLOR_BLUE)
                see_lp = LayoutParams(0, LayoutParams.WRAP_CONTENT, 1.0)
                see_lp.setMargins(dp(activity, 8), 0, 0, 0)
                button_row.addView(see_btn, see_lp)

                logout_btn = Button(activity)
                logout_btn.setText("LOGOUT")
                _style_button(activity, logout_btn, "#475569")
                logout_lp = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT)
                logout_lp.setMargins(0, dp(activity, 8), 0, 0)
                root.addView(logout_btn, logout_lp)

                state = {"dialog": None}

                def finish(action):
                    result["action"] = action
                    result["device_id"] = str(device_field.getText().toString()).strip()
                    result["date"] = str(date_field.getText().toString()).strip()
                    result["time"] = str(time_field.getText().toString()).strip()
                    result["name"] = str(name_field.getText().toString()).strip()
                    if state["dialog"] is not None:
                        state["dialog"].dismiss()
                    done.set()

                class SaveListener(dynamic_proxy(OnClickListener)):
                    def __init__(self):
                        super().__init__()

                    def onClick(self, view):
                        if not str(device_field.getText().toString()).strip():
                            device_field.setError("Device ID is required")
                            return
                        if not str(date_field.getText().toString()).strip():
                            date_field.setError("Date is required")
                            return
                        if not str(time_field.getText().toString()).strip():
                            time_field.setError("Time is required")
                            return
                        finish("save")

                class SeeListener(dynamic_proxy(OnClickListener)):
                    def __init__(self):
                        super().__init__()

                    def onClick(self, view):
                        finish("see")

                class LogoutListener(dynamic_proxy(OnClickListener)):
                    def __init__(self):
                        super().__init__()

                    def onClick(self, view):
                        finish("logout")

                class CancelListener(dynamic_proxy(OnCancelListener)):
                    def __init__(self):
                        super().__init__()

                    def onCancel(self, dialog):
                        result["action"] = "logout"
                        done.set()

                listeners = [SaveListener(), SeeListener(), LogoutListener(), CancelListener()]
                proxies.extend(listeners)
                save_btn.setOnClickListener(listeners[0])
                see_btn.setOnClickListener(listeners[1])
                logout_btn.setOnClickListener(listeners[2])

                builder = Builder(activity)
                builder.setView(root)
                builder.setCancelable(True)
                builder.setOnCancelListener(listeners[3])
                dialog = builder.create()
                state["dialog"] = dialog
                dialog.show()
                try:
                    window = dialog.getWindow()
                    if window is not None:
                        window.setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))
                except Exception:
                    pass
            except Exception as exc:
                result["error"] = str(exc)
                done.set()

    activity.runOnUiThread(BuildRunnable())
    _wait_dialog(done, result)
    return result


def confirm_delete_dialog(device_id):
    activity = get_main_activity()
    if activity is None:
        return False
    Builder = jclass("android.app.AlertDialog$Builder")
    Runnable = jclass("java.lang.Runnable")
    DialogClick = jclass("android.content.DialogInterface$OnClickListener")
    done = threading.Event()
    result = {"confirmed": False}
    refs = []

    class BuildRunnable(dynamic_proxy(Runnable)):
        def __init__(self):
            super().__init__()

        def run(self):
            try:
                builder = Builder(activity)
                builder.setTitle("Delete Device")
                builder.setMessage("Delete this device?\n\n{}".format(device_id))
                builder.setCancelable(False)

                class YesListener(dynamic_proxy(DialogClick)):
                    def __init__(self):
                        super().__init__()

                    def onClick(self, dialog, which):
                        result["confirmed"] = True
                        done.set()

                class NoListener(dynamic_proxy(DialogClick)):
                    def __init__(self):
                        super().__init__()

                    def onClick(self, dialog, which):
                        result["confirmed"] = False
                        done.set()

                yes = YesListener()
                no = NoListener()
                refs.extend([yes, no])
                builder.setPositiveButton("DELETE", yes)
                builder.setNegativeButton("CANCEL", no)
                dialog = builder.create()
                dialog.show()
            except Exception:
                done.set()

    activity.runOnUiThread(BuildRunnable())
    done.wait()
    return result["confirmed"]


def show_records_dialog(username, user_config, records):
    activity = get_main_activity()
    if activity is None:
        raise RuntimeError("Aura MainActivity is not available.")

    Builder = jclass("android.app.AlertDialog$Builder")
    LinearLayout = jclass("android.widget.LinearLayout")
    LayoutParams = jclass("android.widget.LinearLayout$LayoutParams")
    TextView = jclass("android.widget.TextView")
    Button = jclass("android.widget.Button")
    RadioButton = jclass("android.widget.RadioButton")
    ScrollView = jclass("android.widget.ScrollView")
    Color = jclass("android.graphics.Color")
    Gravity = jclass("android.view.Gravity")
    Typeface = jclass("android.graphics.Typeface")
    OnClickListener = jclass("android.view.View$OnClickListener")
    OnCancelListener = jclass("android.content.DialogInterface$OnCancelListener")
    Runnable = jclass("java.lang.Runnable")
    ColorDrawable = jclass("android.graphics.drawable.ColorDrawable")

    done = threading.Event()
    result = {"action": "close", "device_id": None, "error": None}
    proxies = []

    class BuildRunnable(dynamic_proxy(Runnable)):
        def __init__(self):
            super().__init__()

        def run(self):
            try:
                root = LinearLayout(activity)
                root.setOrientation(LinearLayout.VERTICAL)
                root.setPadding(dp(activity, 16), dp(activity, 15), dp(activity, 16), dp(activity, 14))
                root.setBackground(make_background(activity, COLOR_BG, 18, "#334155"))

                title = TextView(activity)
                title.setText("Device Records")
                title.setTextColor(Color.parseColor(COLOR_TEXT))
                title.setTextSize(20.0)
                title.setTypeface(Typeface.DEFAULT_BOLD)
                root.addView(title, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT))

                limit = max(0, int(user_config.get("total_devices", 0)))
                summary = TextView(activity)
                summary.setText("User: {}    {}/{} Devices".format(username, len(records), limit))
                summary.setTextColor(Color.parseColor(COLOR_MUTED))
                summary.setTextSize(12.5)
                summary_lp = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT)
                summary_lp.setMargins(0, dp(activity, 5), 0, dp(activity, 10))
                root.addView(summary, summary_lp)

                scroll = ScrollView(activity)
                scroll_lp = LayoutParams(LayoutParams.MATCH_PARENT, dp(activity, 350))
                root.addView(scroll, scroll_lp)
                list_box = LinearLayout(activity)
                list_box.setOrientation(LinearLayout.VERTICAL)
                scroll.addView(list_box)

                selected = {"index": None, "radio": None}
                selection_text = TextView(activity)
                selection_text.setText("0 Device selected")
                selection_text.setTextColor(Color.parseColor(COLOR_MUTED))
                selection_text.setTextSize(13.0)
                selection_lp = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT)
                selection_lp.setMargins(0, dp(activity, 9), 0, dp(activity, 7))
                root.addView(selection_text, selection_lp)

                if not records:
                    empty = TextView(activity)
                    empty.setText("No device records found for this user.")
                    empty.setTextColor(Color.parseColor(COLOR_MUTED))
                    empty.setTextSize(14.0)
                    empty.setPadding(dp(activity, 8), dp(activity, 20), dp(activity, 8), dp(activity, 20))
                    list_box.addView(empty)

                for index, record in enumerate(records):
                    row = LinearLayout(activity)
                    row.setOrientation(LinearLayout.HORIZONTAL)
                    row.setGravity(Gravity.CENTER_VERTICAL)
                    row.setPadding(dp(activity, 8), dp(activity, 9), dp(activity, 8), dp(activity, 9))
                    row.setBackground(make_background(activity, COLOR_CARD, 12, "#334155"))
                    row_lp = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT)
                    row_lp.setMargins(0, 0, 0, dp(activity, 8))
                    list_box.addView(row, row_lp)

                    radio = RadioButton(activity)
                    try:
                        radio.setButtonTintList(None)
                    except Exception:
                        pass
                    row.addView(radio, LayoutParams(dp(activity, 42), LayoutParams.WRAP_CONTENT))

                    details = LinearLayout(activity)
                    details.setOrientation(LinearLayout.VERTICAL)
                    row.addView(details, LayoutParams(0, LayoutParams.WRAP_CONTENT, 1.0))

                    name = str(record.get("name", "")).strip() or "Unnamed Device"
                    name_tv = TextView(activity)
                    name_tv.setText(name)
                    name_tv.setTextColor(Color.parseColor(COLOR_TEXT))
                    name_tv.setTextSize(15.0)
                    name_tv.setTypeface(Typeface.DEFAULT_BOLD)
                    details.addView(name_tv)

                    id_tv = TextView(activity)
                    id_tv.setText(str(record.get("device_id", "")))
                    id_tv.setTextColor(Color.parseColor("#CBD5E1"))
                    id_tv.setTextSize(12.5)
                    details.addView(id_tv)

                    expiry_tv = TextView(activity)
                    expiry_text = "{} | {}".format(record.get("date", ""), record.get("time", ""))
                    expiry_tv.setText(expiry_text)
                    expiry_tv.setTextColor(Color.parseColor(COLOR_MUTED))
                    expiry_tv.setTextSize(12.0)
                    details.addView(expiry_tv)

                    def select_row(i=index, rb=radio):
                        if selected["radio"] is not None and selected["radio"] != rb:
                            selected["radio"].setChecked(False)
                        selected["index"] = i
                        selected["radio"] = rb
                        rb.setChecked(True)
                        selection_text.setText("1 Device selected")
                        delete_btn.setEnabled(True)
                        delete_btn.setAlpha(1.0)

                    class RowListener(dynamic_proxy(OnClickListener)):
                        def __init__(self, callback):
                            super().__init__()
                            self.callback = callback

                        def onClick(self, view):
                            self.callback()

                    row_listener = RowListener(select_row)
                    radio_listener = RowListener(select_row)
                    refs = [row_listener, radio_listener]
                    proxies.extend(refs)
                    row.setOnClickListener(row_listener)
                    radio.setOnClickListener(radio_listener)

                button_row = LinearLayout(activity)
                button_row.setOrientation(LinearLayout.HORIZONTAL)
                button_lp = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT)
                button_lp.setMargins(0, dp(activity, 4), 0, 0)
                root.addView(button_row, button_lp)

                delete_btn = Button(activity)
                delete_btn.setText("DELETE")
                _style_button(activity, delete_btn, COLOR_RED)
                delete_btn.setEnabled(False)
                delete_btn.setAlpha(0.45)
                button_row.addView(delete_btn, LayoutParams(0, LayoutParams.WRAP_CONTENT, 1.0))

                close_btn = Button(activity)
                close_btn.setText("CLOSE")
                _style_button(activity, close_btn, "#475569")
                close_lp = LayoutParams(0, LayoutParams.WRAP_CONTENT, 1.0)
                close_lp.setMargins(dp(activity, 8), 0, 0, 0)
                button_row.addView(close_btn, close_lp)

                state = {"dialog": None}

                class DeleteListener(dynamic_proxy(OnClickListener)):
                    def __init__(self):
                        super().__init__()

                    def onClick(self, view):
                        if selected["index"] is None:
                            return
                        result["action"] = "delete"
                        result["device_id"] = str(records[selected["index"]].get("device_id", ""))
                        if state["dialog"] is not None:
                            state["dialog"].dismiss()
                        done.set()

                class CloseListener(dynamic_proxy(OnClickListener)):
                    def __init__(self):
                        super().__init__()

                    def onClick(self, view):
                        result["action"] = "close"
                        if state["dialog"] is not None:
                            state["dialog"].dismiss()
                        done.set()

                class CancelListener(dynamic_proxy(OnCancelListener)):
                    def __init__(self):
                        super().__init__()

                    def onCancel(self, dialog):
                        done.set()

                listeners = [DeleteListener(), CloseListener(), CancelListener()]
                proxies.extend(listeners)
                delete_btn.setOnClickListener(listeners[0])
                close_btn.setOnClickListener(listeners[1])

                builder = Builder(activity)
                builder.setView(root)
                builder.setCancelable(True)
                builder.setOnCancelListener(listeners[2])
                dialog = builder.create()
                state["dialog"] = dialog
                dialog.show()
                try:
                    window = dialog.getWindow()
                    if window is not None:
                        window.setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))
                except Exception:
                    pass
            except Exception as exc:
                result["error"] = str(exc)
                done.set()

    activity.runOnUiThread(BuildRunnable())
    _wait_dialog(done, result)
    return result


# ==========================================================
# ORIGINAL SUBSCRIPTION VERIFICATION (GitHub-backed)
# ==========================================================
def verify_subscription():
    """Original Master Trial-first subscription flow, now backed by GitHub records."""
    try:
        android_id = get_android_id()
        data, _ = github_load_data()
    except Exception as exc:
        message = "Could not load subscription data from GitHub.\n{}".format(exc)
        print(message)
        show_alert("Connection Error", message)
        return False

    now_bd = None

    # 1. Global Master Trial is checked first and stays outside ALLOWED_USERS.
    master_key = str(data.get("MASTER_KEY", "")).strip()
    master_expiry_str = str(data.get("MASTER_EXPIRY", "")).strip()
    if master_key and master_expiry_str:
        now_bd = get_online_bd_datetime()
        if now_bd is None:
            message = "Internet connection required to verify online date and time."
            print(message)
            show_alert("Connection Error", message)
            return False
        try:
            master_expiry_dt = parse_expiry_datetime(master_expiry_str)
        except ValueError as exc:
            show_alert("Configuration Error", "Invalid MASTER_EXPIRY in GitHub file: {}".format(exc))
            return False

        if now_bd <= master_expiry_dt:
            formatted_expiry = master_expiry_dt.strftime("%Y-%m-%d %I:%M %p (BD)")
            message = (
                "Trial On\n"
                "Android Id: {}\n"
                "Date, time: {}".format(android_id, formatted_expiry)
            )
            print(message)
            show_alert("Trial On", message)
            return True
        # Master Trial expired: continue to normal Android ID subscription check.

    # 2. Normal Android ID lookup in records owned by an ALLOWED_USERS entry.
    try:
        record = find_android_device_record(data, android_id)
    except Exception as exc:
        show_alert("Configuration Error", str(exc))
        return False

    if record is None:
        copy_android_id(android_id)
        message = "Android id: {}\n{}".format(android_id, CONTACT_INFO)
        print(message)
        show_alert("Access Denied", message)
        time.sleep(0.3)
        open_external_url(CHANNEL_URL)
        return False

    owner_name, user_config = find_record_owner_config(data, record)
    if not owner_name:
        copy_android_id(android_id)
        message = "Android id: {}\nUser permission was removed.\n{}".format(android_id, CONTACT_INFO)
        print(message)
        show_alert("Access Denied", message)
        time.sleep(0.3)
        open_external_url(CHANNEL_URL)
        return False

    # 3. Online Bangladesh time for User Expiry and Device Expiry.
    if now_bd is None:
        now_bd = get_online_bd_datetime()
        if now_bd is None:
            message = "Internet connection required to verify online date and time."
            print(message)
            show_alert("Connection Error", message)
            return False

    try:
        user_expiry_dt = parse_expiry_datetime(user_config.get("expiry", ""))
        device_expiry_dt, _, _ = parse_device_datetime(
            record.get("date", ""), record.get("time", "")
        )
    except Exception as exc:
        show_alert("Configuration Error", "Invalid User/Device expiry data: {}".format(exc))
        return False

    # User expiry disables every device owned by that User.
    if now_bd > user_expiry_dt:
        copy_android_id(android_id)
        message = (
            "User subscription expired.\n"
            "Android id: {}\n"
            "User: {}\n{}".format(android_id, owner_name, CONTACT_INFO)
        )
        print(message)
        show_alert("Subscription Expired", message)
        time.sleep(0.3)
        open_external_url(CHANNEL_URL)
        return False

    # Device expiry disables only this particular Android ID.
    if now_bd > device_expiry_dt:
        copy_android_id(android_id)
        message = "Date is over.\nAndroid id: {}\n{}".format(android_id, CONTACT_INFO)
        print(message)
        show_alert("Subscription Expired", message)
        time.sleep(0.3)
        open_external_url(CHANNEL_URL)
        return False

    formatted_device_expiry = device_expiry_dt.strftime("%Y-%m-%d %I:%M %p (BD)")
    formatted_user_expiry = user_expiry_dt.strftime("%Y-%m-%d %I:%M %p (BD)")
    message = (
        "Subscription On\n"
        "Android Id: {}\n"
        "User: {}\n"
        "Device expiry: {}\n"
        "User expiry: {}".format(
            android_id, owner_name, formatted_device_expiry, formatted_user_expiry
        )
    )
    print(message)
    show_alert("Subscription On", message)
    return True


# ==========================================================
# DEVICE MANAGER GUI FLOW
# ==========================================================
def run_device_manager():
    """Ask for Admin Id + User Password, then manage only that User's records."""
    global _SESSION_ADMIN_ID

    while True:
        try:
            credentials = show_login_dialog()
            if not credentials or not credentials.get("admin_id"):
                _SESSION_ADMIN_ID = ""
                print("NexaAura closed.")
                return

            # Admin Id is the GitHub fine-grained token. It is memory-only.
            _SESSION_ADMIN_ID = str(credentials["admin_id"]).strip()
            password_input = str(credentials.get("password") or "").strip()

            # Fetch repository data only after the Admin Id has been entered.
            data, _ = github_load_data()
            user_name, user_config = find_user_config(data, password_input)
            if not user_name:
                _SESSION_ADMIN_ID = ""
                show_alert("Access Denied", "Password is incorrect or User is not allowed.")
                continue

            now_bd = require_online_time()
            active, expiry = user_is_active(user_config, now_bd)
            if not active:
                _SESSION_ADMIN_ID = ""
                show_alert(
                    "User Expired",
                    "{} access expired on {} (BD).".format(
                        user_name, expiry.strftime("%Y-%m-%d %I:%M %p")
                    ),
                )
                continue

            # Session and Admin Id remain in memory only while this login is active.
            logout = False
            while not logout:
                try:
                    data, _ = github_load_data()
                    current_name, current_config = find_user_config(data, user_name)
                    if not current_name:
                        show_alert("Access Revoked", "This User was removed by Admin.")
                        logout = True
                        break

                    now_bd = require_online_time()
                    active, expiry = user_is_active(current_config, now_bd)
                    if not active:
                        show_alert(
                            "User Expired",
                            "{} access expired on {} (BD).".format(
                                current_name, expiry.strftime("%Y-%m-%d %I:%M %p")
                            ),
                        )
                        logout = True
                        break

                    records = owner_records(data, current_name)
                    action = show_input_dialog(current_name, current_config, records)

                    if action["action"] == "logout":
                        logout = True
                        break

                    if action["action"] == "save":
                        try:
                            _, date_normal, time_normal = parse_device_datetime(
                                action["date"], action["time"]
                            )
                            result, count = github_upsert_record(
                                current_name,
                                action["device_id"],
                                date_normal,
                                time_normal,
                                action["name"],
                            )
                            if result == "added":
                                show_alert(
                                    "Saved Successfully",
                                    "New device added.\n{}/{} Devices".format(
                                        count, int(current_config.get("total_devices", 0))
                                    ),
                                )
                            else:
                                show_alert(
                                    "Updated Successfully",
                                    "Existing Device ID updated in the same row.",
                                )
                        except Exception as exc:
                            show_alert("Save Failed", str(exc))
                            print("Save error:", exc)

                    elif action["action"] == "see":
                        while True:
                            try:
                                fresh_data, _ = github_load_data()
                                fresh_name, fresh_config = find_user_config(fresh_data, current_name)
                                if not fresh_name:
                                    show_alert("Access Revoked", "This User was removed by Admin.")
                                    break
                                now_bd = require_online_time()
                                active, expiry = user_is_active(fresh_config, now_bd)
                                if not active:
                                    show_alert("User Expired", "User subscription has expired.")
                                    logout = True
                                    break
                                fresh_records = owner_records(fresh_data, fresh_name)
                                selected = show_records_dialog(
                                    fresh_name, fresh_config, fresh_records
                                )
                                if selected["action"] != "delete":
                                    break
                                device_id = selected.get("device_id", "")
                                if not confirm_delete_dialog(device_id):
                                    continue
                                try:
                                    count = github_delete_record(fresh_name, device_id)
                                    show_toast(
                                        "Device deleted. {}/{} slots used.".format(
                                            count, int(fresh_config.get("total_devices", 0))
                                        )
                                    )
                                except Exception as exc:
                                    show_alert("Delete Failed", str(exc))
                                    break
                            except Exception as exc:
                                show_alert("SEE Failed", str(exc))
                                break

                except Exception as exc:
                    show_alert("Error", str(exc))
                    print("Session error:", exc)
                    logout = True

            # Require Admin Id and Password again after logout.
            _SESSION_ADMIN_ID = ""

        except Exception as exc:
            _SESSION_ADMIN_ID = ""
            show_alert("Login / GitHub Error", str(exc))
            print("Login error:", exc)
            # Let the user re-enter the Admin Id if a token was invalid or network failed.
            continue


def run_subscription_verification():
    """Prompt for Admin Id at runtime, then run the original Android-ID check."""
    global _SESSION_ADMIN_ID
    try:
        _SESSION_ADMIN_ID = str(show_admin_id_dialog() or "").strip()
        if not _SESSION_ADMIN_ID:
            print("Verification cancelled.")
            return False
        if verify_subscription():
            # Put/call the original app automation steps here after successful verification.
            return True
        return False
    except Exception as exc:
        show_alert("Verification Error", str(exc))
        print("Verification error:", exc)
        return False
    finally:
        _SESSION_ADMIN_ID = ""


# ==========================================================
# ENTRY POINT
# ==========================================================
if __name__ == "__main__":
    if str(RUN_MODE).strip().upper() == "MANAGER":
        run_device_manager()
    elif str(RUN_MODE).strip().upper() == "VERIFY":
        if run_subscription_verification():
            # Put the app's existing automation steps here, or call them here.
            pass
    else:
        show_alert("Configuration Error", 'RUN_MODE must be "MANAGER" or "VERIFY".')
