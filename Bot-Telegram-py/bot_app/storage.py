import json
import json
import logging
import os
from datetime import datetime, timedelta

from .app_context import (
    BLOCKED_SLOTS_FILE,
    BOOKED_SLOTS_FILE,
    LEADS_FILE,
    TIMEZONE_NAME,
    TZ,
    USER_PROGRESS_FILE,
    storage_lock,
)


def load_json_list(path: str):
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        logging.exception(f"Failed to load {path}")
        return []


def save_json_list(path: str, data: list):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def normalize_slot(slot: str) -> str:
    return " ".join(slot.strip().split())


def parse_slot_to_dt(slot: str):
    slot = normalize_slot(slot)
    try:
        dt = datetime.strptime(f"{slot}.{datetime.now(TZ).year}", "%d.%m %H:%M.%Y")
        dt = dt.replace(tzinfo=TZ)
        if dt < datetime.now(TZ) - timedelta(days=1):
            dt = dt.replace(year=dt.year + 1)
        return dt
    except ValueError:
        return None


def get_booked_slots() -> set:
    return {normalize_slot(x) for x in load_json_list(BOOKED_SLOTS_FILE)}


def get_blocked_slots() -> set:
    return {normalize_slot(x) for x in load_json_list(BLOCKED_SLOTS_FILE)}


def add_booked_slot(slot: str):
    items = load_json_list(BOOKED_SLOTS_FILE)
    slot = normalize_slot(slot)
    normalized = {normalize_slot(x) for x in items}
    if slot not in normalized:
        items.append(slot)
        save_json_list(BOOKED_SLOTS_FILE, items)


def add_blocked_slot(slot: str):
    items = load_json_list(BLOCKED_SLOTS_FILE)
    slot = normalize_slot(slot)
    normalized = {normalize_slot(x) for x in items}
    if len(slot) == 5 and slot[2] == ".":
        day_slots = [f"{slot} 12:00", f"{slot} 16:00", f"{slot} 20:00"]
        for day_slot in day_slots:
            if day_slot not in normalized:
                items.append(day_slot)
                normalized.add(day_slot)
    else:
        if slot not in normalized:
            items.append(slot)
    save_json_list(BLOCKED_SLOTS_FILE, items)


def remove_blocked_slot(slot: str):
    slot = normalize_slot(slot)
    if len(slot) == 5 and slot[2] == ".":
        day_slots = {f"{slot} 12:00", f"{slot} 16:00", f"{slot} 20:00"}
        items = [x for x in load_json_list(BLOCKED_SLOTS_FILE) if normalize_slot(x) not in day_slots]
    else:
        items = [x for x in load_json_list(BLOCKED_SLOTS_FILE) if normalize_slot(x) != slot]
    save_json_list(BLOCKED_SLOTS_FILE, items)


def load_progress_map():
    if not os.path.exists(USER_PROGRESS_FILE):
        return {}
    try:
        with open(USER_PROGRESS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        logging.exception(f"Failed to load {USER_PROGRESS_FILE}")
        return {}


def save_progress_map(data: dict):
    with open(USER_PROGRESS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_user_progress(user_id: int):
    return load_progress_map().get(str(user_id))


def set_user_progress(user_id: int, step: str, payload: dict):
    data = load_progress_map()
    data[str(user_id)] = {
        "step": step,
        "payload": payload,
        "updated_at": datetime.now(TZ).isoformat(timespec="seconds"),
    }
    save_progress_map(data)


def clear_user_progress(user_id: int):
    data = load_progress_map()
    if str(user_id) in data:
        del data[str(user_id)]
        save_progress_map(data)


def append_lead_to_file(lead: dict):
    data = load_json_list(LEADS_FILE)
    data.append(lead)
    save_json_list(LEADS_FILE, data)


def is_admin(user_id: int, admin_user_id: int) -> bool:
    return user_id == admin_user_id


def build_slots(days_ahead=7, per_day=3):
    times = ["12:00", "16:00", "20:00"]
    now = datetime.now(TZ)
    booked = get_booked_slots()
    blocked = get_blocked_slots()
    slots = []
    for d in range(days_ahead):
        date = now.date() + timedelta(days=d)
        for t in times[:per_day]:
            slot = f"{date.strftime('%d.%m')} {t}"
            norm_slot = normalize_slot(slot)
            slot_dt = parse_slot_to_dt(slot)
            if slot_dt is None or slot_dt <= now:
                continue
            if norm_slot in booked or norm_slot in blocked:
                continue
            slots.append(slot)
    return slots[:12]


async def reserve_slot(slot: str) -> bool:
    slot = normalize_slot(slot)
    async with storage_lock:
        if slot in get_booked_slots() or slot in get_blocked_slots():
            return False
        add_booked_slot(slot)
        return True


#ЛОГИ


USERS_FILE = "users.json"


def add_user(user_id: int):

    if not os.path.exists(USERS_FILE):
        with open(USERS_FILE, "w", encoding="utf-8") as f:
            json.dump([], f)

    users = load_json_list(USERS_FILE)

    if user_id not in users:
        users.append(user_id)
        save_json_list(USERS_FILE, users)


def get_users_count():

    if not os.path.exists(USERS_FILE):
        with open(USERS_FILE, "w", encoding="utf-8") as f:
            json.dump([], f)

    users = load_json_list(USERS_FILE)

    return len(users)

