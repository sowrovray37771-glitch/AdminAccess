# -*- coding: utf-8 -*-
"""NexaAura GitHub database.

Admin edits MASTER_KEY, MASTER_EXPIRY and ALLOWED_USERS manually.
Aura Device Manager updates DEVICE_RECORDS only.
Keep this repository PRIVATE. This file contains User and Android ID data.
"""

# GLOBAL TRIAL: kept OUTSIDE ALLOWED_USERS, just like the original Master Key flow.
# Non-empty key + expiry enables Trial for every Android ID until this expiry.
# After it expires, normal per-User Android ID checks run.
# Set both to "" to disable the global trial immediately.
MASTER_KEY = "PREYONKORNEXATRIAL"
MASTER_EXPIRY = "2026-12-25 11:59 PM"

# Each User Name is used as that User's login/access phrase in the GUI.
# Change names, expiry and total_devices here whenever needed.
ALLOWED_USERS = {
    "Sowrov12": {
        "user_id": "USR001",  # Keep this ID unchanged if you rename Sowrov12.
        "expiry": "2027-01-15 02:00 PM",
        "total_devices": 10,
    },
    "Sumon55": {
        "user_id": "USR002",  # Keep this ID unchanged if you rename Sumon55.
        "expiry": "2027-02-15 11:59 PM",
        "total_devices": 10,
    },
    # "AnotherUser": {"user_id": "USR003", "expiry": "2027-03-01 11:59 PM", "total_devices": 10},
}

# Aura manages this list. Do not delete it; records are appended/updated here.
# Each row: owner, device_id, date, time, name (name is only a comment).
DEVICE_RECORDS = []
