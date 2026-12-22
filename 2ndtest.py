
# -*- coding: utf-8 -*-
"""NexaAura GitHub database file.

Admin edits MASTER_KEY, MASTER_EXPIRY and ALLOWED_USERS manually in GitHub.
Aura updates DEVICE_RECORDS only.
Keep this repository PRIVATE: this file contains account and device data.
"""

# Global trial switch, kept separate from ALLOWED_USERS.
# A non-empty MASTER_KEY enables the global trial until MASTER_EXPIRY.
# After the trial expires, the manager phone must exist as an active device record.
MASTER_KEY = "PREYONKORNEXATRIAL"
MASTER_EXPIRY = "2026-12-25 11:59 PM"

# Each user name acts as that user's access password.
# Edit these names, expiry values and device limits yourself in GitHub.
ALLOWED_USERS = {
    "Sowrov12": {
        "expiry": "2027-01-15 02:00 PM",
        "total_devices": 10,
    },
    "Sumon55": {
        "expiry": "2027-02-15 11:59 PM",
        "total_devices": 10,
    },
    # "AnotherUser": {"expiry": "2027-03-01 11:59 PM", "total_devices": 10},
}

# Aura app maintains this list. Do not edit manually unless you know the structure.
DEVICE_RECORDS = []
