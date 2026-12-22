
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
