"""
Flask web wrapper for the existing AI-Based Smart Parking System.

Connects directly to the unmodified `smart_parking.py` module so every
slot state, search trace, rule, fee calculation, and activity log entry
behaves identically to the command-line application.
"""

from __future__ import annotations

import contextlib
import io
import threading
from typing import Any, Dict

from flask import Flask, jsonify, render_template, request

import smart_parking
from smart_parking import (
    HOURLY_RATES,
    VALID_VEHICLE_TYPES,
    ParkingSlot,
    SmartParkingSystem,
)

app = Flask(__name__)

# Single shared parking lot instance, initialized exactly like run_interactive().
parking_system = SmartParkingSystem(preload_sample=True)
state_lock = threading.Lock()


def serialize_slot(slot: ParkingSlot) -> Dict[str, Any]:
    return {
        "slot_id": slot.slot_id,
        "zone": slot.zone,
        "distance_m": slot.distance_m,
        "slot_type": slot.slot_type,
        "status": slot.status,
        "is_vacant": slot.is_vacant,
        "state_bit": slot.state_bit,
        "vehicle_number": slot.vehicle_number,
        "vehicle_type": slot.vehicle_type,
        "entry_time": slot.entry_time.strftime("%Y-%m-%d %H:%M:%S")
        if slot.entry_time
        else None,
    }


def serialize_state() -> Dict[str, Any]:
    summary = parking_system.get_summary()
    occupancy_pct = (
        (summary["occupied"] / summary["total"]) * 100 if summary["total"] else 0.0
    )
    return {
        "slots": [serialize_slot(slot) for slot in parking_system.slots],
        "summary": {
            **summary,
            "occupancy_pct": round(occupancy_pct, 1),
        },
        "state_vector": parking_system.get_state_vector(),
        "activity_log": list(parking_system.activity_log),
        "vehicle_types": list(VALID_VEHICLE_TYPES),
        "hourly_rates": dict(HOURLY_RATES),
    }


@app.route("/")
def index() -> str:
    return render_template(
        "index.html",
        vehicle_types=VALID_VEHICLE_TYPES,
        hourly_rates=HOURLY_RATES,
    )


@app.route("/api/state", methods=["GET"])
def api_state():
    with state_lock:
        return jsonify(serialize_state())


@app.route("/api/search-first", methods=["GET"])
def api_search_first():
    with state_lock:
        slot, trace = parking_system.find_first_available_slot()
        if slot is not None:
            message = (
                f"First vacant slot: {slot.slot_id} "
                f"({slot.zone}, {slot.slot_type}, {slot.distance_m}m from entrance)."
            )
            slot_data = serialize_slot(slot)
        else:
            message = "No vacant parking slots found."
            slot_data = None
        return jsonify(
            {
                "found": slot is not None,
                "slot": slot_data,
                "search_trace": trace,
                "message": message,
            }
        )


@app.route("/api/park", methods=["POST"])
def api_park():
    payload = request.get_json(silent=True) or {}
    raw_plate = str(payload.get("vehicle_number", ""))
    raw_type = str(payload.get("vehicle_type", ""))

    with state_lock:
        result = parking_system.allocate_vehicle(raw_plate, raw_type)
        response = {
            "success": result.success,
            "message": result.message,
            "slot": serialize_slot(result.slot) if result.slot else None,
            "rules_fired": result.rules_fired,
            "search_trace": result.search_trace,
            "state": serialize_state(),
        }
    return jsonify(response)


@app.route("/api/exit", methods=["POST"])
def api_exit():
    payload = request.get_json(silent=True) or {}
    identifier = str(payload.get("identifier", ""))

    with state_lock:
        result = parking_system.release_vehicle(identifier)
        response = {
            "success": result.success,
            "message": result.message,
            "slot": serialize_slot(result.slot) if result.slot else None,
            "rules_fired": result.rules_fired,
            "fee": result.fee,
            "duration_minutes": result.duration_minutes,
            "state": serialize_state(),
        }
    return jsonify(response)


@app.route("/api/reset", methods=["POST"])
def api_reset():
    with state_lock:
        parking_system.reset_all_slots()
        return jsonify(
            {
                "success": True,
                "message": "All 12 slots have been reset to VACANT.",
                "state": serialize_state(),
            }
        )


@app.route("/api/demo", methods=["POST"])
def api_demo():
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        smart_parking.run_demo()
    return jsonify({"output": buffer.getvalue()})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
