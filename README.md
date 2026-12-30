# AI-Based Smart Parking System (Batch 15)

College AI Programming Assignment #16 — intelligent parking management application in pure Python (no external libraries required).

## Problem Statement
Develop an intelligent parking management application that identifies available parking spaces and allocates a suitable parking slot to incoming vehicles.

## Assignment Requirements Checklist
- [x] Represent a parking area with at least 10 parking slots (**12 slots: `P01`–`P12`** across Zones A, B, and C).
- [x] Mark each slot as `OCCUPIED` or `VACANT` (with vehicle plate, vehicle type, and entry time).
- [x] Search for the first available parking slot (ordered by proximity to the entrance, with step-by-step search trace).
- [x] Allocate the slot automatically and update its status back to `VACANT` when a vehicle exits (supports exiting by Slot ID or Vehicle Number, case-insensitive).

## How to Run

### Interactive Menu Mode
```bash
python smart_parking.py
```

### Automated Demo Mode
```bash
python smart_parking.py --demo
```

## AI Concepts Mapped to Code

| AI Concept | Implementation in `smart_parking.py` |
|---|---|
| **State Representation** | `ParkingSlot` dataclass stores slot attributes (`slot_id`, `zone`, `distance_m`, `slot_type`, `status`, `vehicle_number`, `vehicle_type`, `entry_time`). `get_state_vector()` returns a binary vector `[s1, ..., s12]` where `0 = VACANT` and `1 = OCCUPIED`. |
| **Search Algorithms** | `find_first_available_slot()` and `search_suitable_slot()` perform Linear Search ordered by distance from the entrance (`P01` → `P12`, O(n) time, O(1) auxiliary space) and record a full step-by-step search trace. |
| **Rule-Based Decision-Making** | `allocate_vehicle()` and `release_vehicle()` apply explicit IF–THEN rules (`R1`–`R8` for entry, `E1`–`E5` for exit) including validation, duplicate prevention, full-lot handling, exact-type matching, fallback rules, reservation of `ACCESSIBLE` slots, and rule-based hourly billing. |

## Parking Layout (12 Slots)

| Zone | Slots | Distance from Entrance | Types |
|---|---|---|---|
| Zone A | `P01`–`P04` | 10m – 25m | 1 `ACCESSIBLE`, 1 `EV`, 2 `CAR` |
| Zone B | `P05`–`P08` | 35m – 50m | 3 `CAR`, 1 `EV` |
| Zone C | `P09`–`P12` | 60m – 75m | 2 `CAR`, 2 `BIKE` |

## Production Rules Summary

### Entry Rules
- **R1**: IF vehicle number is empty → reject entry.
- **R2**: IF vehicle type is invalid → reject entry.
- **R3**: IF vehicle is already parked inside → reject duplicate allocation.
- **R4**: IF vacant slots == 0 → reject entry (Lot FULL).
- **R5**: IF vacant slots exist → search nearest `VACANT` slot matching exact vehicle type.
- **R6**: IF exact type is full → apply fallback rule (`CAR → EV`, `EV → CAR`, `ACCESSIBLE → CAR`).
- **R7**: IF no compatible slot remains → reject entry (`ACCESSIBLE` slots are never reassigned to regular cars/bikes; `BIKE` uses only `BIKE` slots).
- **R8**: IF a suitable slot is found → allocate slot and transition state `VACANT → OCCUPIED`.

### Exit Rules
- **E1–E3**: Validate identifier, locate slot/vehicle, and confirm the slot is currently `OCCUPIED`.
- **E4**: Transition state `OCCUPIED → VACANT` and clear vehicle details.
- **E5**: Calculate parking fee based on elapsed duration (minimum 1 hour billed):
  - `BIKE`: Rs. 10/hr
  - `ACCESSIBLE`: Rs. 15/hr
  - `CAR`: Rs. 30/hr
  - `EV`: Rs. 40/hr

## Quick Viva Notes
- **Why distance-ordered linear search?** Parking lots are typically numbered sequentially from the entrance, so linear scanning guarantees finding the closest (first) vacant slot in O(n) time with no extra memory.
- **Why include a state vector?** It provides a formal, compact AI state representation (`[1, 0, 1, ...]`) suitable for search, planning, or rule evaluation.
- **What makes it "rule-based AI"?** Allocation and exit decisions are governed by an explicit set of IF–THEN production rules rather than hard-coded single-case logic, and the system prints which rules fired on every decision (explainability).
