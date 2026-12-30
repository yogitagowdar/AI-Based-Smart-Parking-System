"""
AI-Based Smart Parking System (Batch 15)
========================================
College AI Programming Assignment

Problem Statement:
    Develop an intelligent parking management application that identifies
    available parking spaces and allocates a suitable parking slot to
    incoming vehicles.

AI Concepts Demonstrated:
    1. State Representation:
       Each parking slot is modeled with attributes (slot_id, zone, distance,
       slot_type, status, vehicle_number, vehicle_type, entry_time). The entire
       lot can also be represented as a binary state vector (0 = VACANT,
       1 = OCCUPIED).
    2. Search Algorithms:
       Uses Linear Search ordered by distance from the entrance (equivalent to
       breadth-first scanning along the parking lane) to locate the first
       available / suitable parking slot. Displays a step-by-step search trace.
    3. Rule-Based Decision-Making:
       Uses explicit IF-THEN production rules for input validation, duplicate
       vehicle detection, full-lot handling, vehicle-to-slot compatibility
       matching, fallback allocation (while protecting Accessible slots), and
       parking fee calculation on exit.

Usage:
    python smart_parking.py          # Interactive menu mode
    python smart_parking.py --demo   # Automated demonstration mode
"""

from __future__ import annotations

import math
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VALID_VEHICLE_TYPES = ("CAR", "EV", "BIKE", "ACCESSIBLE")

# Rule-based hourly parking rates (in INR)
HOURLY_RATES: Dict[str, int] = {
    "BIKE": 10,
    "CAR": 30,
    "EV": 40,
    "ACCESSIBLE": 15,
}

# Rule-based fallback mapping when preferred slot type is completely occupied.
# Note: ACCESSIBLE slots are intentionally never used as fallback for regular
# cars or bikes to enforce priority/reservation rules.
FALLBACK_RULES: Dict[str, Tuple[str, ...]] = {
    "CAR": ("EV",),
    "EV": ("CAR",),
    "ACCESSIBLE": ("CAR",),
    "BIKE": (),
}


# ---------------------------------------------------------------------------
# 1. STATE REPRESENTATION
# ---------------------------------------------------------------------------

@dataclass
class ParkingSlot:
    """Represents the state of a single parking slot."""

    slot_id: str
    zone: str
    distance_m: int
    slot_type: str  # CAR | EV | BIKE | ACCESSIBLE
    status: str = "VACANT"  # VACANT | OCCUPIED
    vehicle_number: Optional[str] = None
    vehicle_type: Optional[str] = None
    entry_time: Optional[datetime] = None

    @property
    def is_vacant(self) -> bool:
        return self.status == "VACANT"

    @property
    def state_bit(self) -> int:
        """Binary encoding: 0 = VACANT, 1 = OCCUPIED."""
        return 0 if self.is_vacant else 1

    def occupy(self, vehicle_number: str, vehicle_type: str, when: Optional[datetime] = None) -> None:
        self.status = "OCCUPIED"
        self.vehicle_number = vehicle_number
        self.vehicle_type = vehicle_type
        self.entry_time = when or datetime.now()

    def vacate(self) -> Tuple[Optional[str], Optional[str], Optional[datetime]]:
        previous = (self.vehicle_number, self.vehicle_type, self.entry_time)
        self.status = "VACANT"
        self.vehicle_number = None
        self.vehicle_type = None
        self.entry_time = None
        return previous


@dataclass
class AllocationResult:
    """Structured outcome returned by search/allocation/exit decisions."""

    success: bool
    message: str
    slot: Optional[ParkingSlot] = None
    rules_fired: List[str] = field(default_factory=list)
    search_trace: List[str] = field(default_factory=list)
    fee: Optional[int] = None
    duration_minutes: Optional[int] = None


class SmartParkingSystem:
    """Intelligent parking lot manager combining state, search, and rules."""

    def __init__(self, preload_sample: bool = True) -> None:
        # 12 parking slots (>= 10 required), ordered by distance from entrance.
        self.slots: List[ParkingSlot] = [
            ParkingSlot("P01", "Zone A", 10, "ACCESSIBLE"),
            ParkingSlot("P02", "Zone A", 15, "EV"),
            ParkingSlot("P03", "Zone A", 20, "CAR"),
            ParkingSlot("P04", "Zone A", 25, "CAR"),
            ParkingSlot("P05", "Zone B", 35, "CAR"),
            ParkingSlot("P06", "Zone B", 40, "CAR"),
            ParkingSlot("P07", "Zone B", 45, "EV"),
            ParkingSlot("P08", "Zone B", 50, "CAR"),
            ParkingSlot("P09", "Zone C", 60, "CAR"),
            ParkingSlot("P10", "Zone C", 65, "CAR"),
            ParkingSlot("P11", "Zone C", 70, "BIKE"),
            ParkingSlot("P12", "Zone C", 75, "BIKE"),
        ]
        self.activity_log: List[str] = []

        if preload_sample:
            self._load_initial_occupancy()

    def _load_initial_occupancy(self) -> None:
        """Pre-populate a few slots so search skips occupied ones on first run."""
        now = datetime.now()
        samples = [
            ("P01", "KA01DA1001", "ACCESSIBLE", now - timedelta(minutes=95)),
            ("P03", "KA05MN4421", "CAR", now - timedelta(minutes=45)),
            ("P04", "KA03EF8890", "CAR", now - timedelta(minutes=20)),
            ("P11", "KA02BK3030", "BIKE", now - timedelta(minutes=65)),
        ]
        for slot_id, plate, vtype, entry_time in samples:
            slot = self._find_slot_by_id(slot_id)
            if slot is not None:
                slot.occupy(plate, vtype, when=entry_time)
        self._log("INIT: Loaded 12 slots (4 pre-occupied, 8 vacant).")

    # -- Helper utilities ---------------------------------------------------

    def _log(self, entry: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.activity_log.append(f"[{timestamp}] {entry}")

    @staticmethod
    def normalize_plate(plate: str) -> str:
        return re.sub(r"\s+", "", plate.strip().upper())

    @staticmethod
    def normalize_slot_id(raw_id: str) -> str:
        cleaned = raw_id.strip().upper()
        match = re.fullmatch(r"P?(\d+)", cleaned)
        if match:
            return f"P{int(match.group(1)):02d}"
        return cleaned

    def _find_slot_by_id(self, slot_id: str) -> Optional[ParkingSlot]:
        normalized = self.normalize_slot_id(slot_id)
        for slot in self.slots:
            if slot.slot_id == normalized:
                return slot
        return None

    def _find_slot_by_vehicle(self, vehicle_number: str) -> Optional[ParkingSlot]:
        normalized = self.normalize_plate(vehicle_number)
        for slot in self.slots:
            if not slot.is_vacant and slot.vehicle_number == normalized:
                return slot
        return None

    def get_state_vector(self) -> List[int]:
        """Return binary state representation [s1, s2, ..., s12] (0=Vacant, 1=Occupied)."""
        return [slot.state_bit for slot in self.slots]

    def get_summary(self) -> Dict[str, int]:
        total = len(self.slots)
        occupied = sum(slot.state_bit for slot in self.slots)
        vacant = total - occupied
        return {"total": total, "occupied": occupied, "vacant": vacant}

    def reset_all_slots(self) -> None:
        for slot in self.slots:
            slot.vacate()
        self._log("RESET: All 12 slots marked VACANT.")

    # -----------------------------------------------------------------------
    # 2. SEARCH ALGORITHMS
    # -----------------------------------------------------------------------

    def find_first_available_slot(self) -> Tuple[Optional[ParkingSlot], List[str]]:
        """
        Linear Search (distance-ordered from entrance P01 -> P12) to find the
        very first VACANT slot in the parking lot regardless of slot type.
        Time Complexity: O(n), Space Complexity: O(1) auxiliary.
        """
        trace: List[str] = []
        ordered_slots = sorted(self.slots, key=lambda s: s.distance_m)

        for slot in ordered_slots:
            if slot.is_vacant:
                trace.append(
                    f"  Check {slot.slot_id} ({slot.distance_m}m, {slot.slot_type}): "
                    f"VACANT -> FIRST AVAILABLE FOUND!"
                )
                return slot, trace
            trace.append(
                f"  Check {slot.slot_id} ({slot.distance_m}m, {slot.slot_type}): "
                f"OCCUPIED ({slot.vehicle_number}) -> skip"
            )

        trace.append("  Search complete: NO vacant slots available.")
        return None, trace

    def search_suitable_slot(
        self, vehicle_type: str, target_slot_type: str
    ) -> Tuple[Optional[ParkingSlot], List[str]]:
        """
        Linear Search from entrance to find the first VACANT slot whose
        slot_type matches target_slot_type.
        """
        trace: List[str] = []
        ordered_slots = sorted(self.slots, key=lambda s: s.distance_m)

        for slot in ordered_slots:
            if slot.slot_type != target_slot_type:
                trace.append(
                    f"  Check {slot.slot_id} ({slot.distance_m}m, {slot.slot_type}): "
                    f"type mismatch for {vehicle_type} -> skip"
                )
                continue
            if slot.is_vacant:
                trace.append(
                    f"  Check {slot.slot_id} ({slot.distance_m}m, {slot.slot_type}): "
                    f"VACANT & compatible -> MATCH!"
                )
                return slot, trace
            trace.append(
                f"  Check {slot.slot_id} ({slot.distance_m}m, {slot.slot_type}): "
                f"OCCUPIED ({slot.vehicle_number}) -> skip"
            )

        trace.append(
            f"  Pass complete: no VACANT {target_slot_type} slot found."
        )
        return None, trace

    # -----------------------------------------------------------------------
    # 3. RULE-BASED DECISION-MAKING
    # -----------------------------------------------------------------------

    @staticmethod
    def calculate_fee(vehicle_type: str, duration_minutes: int) -> int:
        """Rule-based fee calculation (minimum 1 hour billed)."""
        hours_billed = max(1, math.ceil(duration_minutes / 60))
        rate = HOURLY_RATES.get(vehicle_type, HOURLY_RATES["CAR"])
        return hours_billed * rate

    def allocate_vehicle(self, raw_plate: str, raw_vehicle_type: str) -> AllocationResult:
        """
        Apply IF-THEN production rules and search algorithm to automatically
        allocate the first suitable parking slot to an incoming vehicle.
        """
        rules_fired: List[str] = []
        search_trace: List[str] = []

        plate = self.normalize_plate(raw_plate)
        vtype = raw_vehicle_type.strip().upper()

        # Rule 1: Validate vehicle number
        if not plate:
            rules_fired.append("R1: IF plate is empty THEN reject entry.")
            return AllocationResult(
                success=False,
                message="Vehicle number cannot be empty.",
                rules_fired=rules_fired,
            )

        # Rule 2: Validate vehicle type
        if vtype not in VALID_VEHICLE_TYPES:
            rules_fired.append(
                f"R2: IF vehicle_type not in {VALID_VEHICLE_TYPES} THEN reject entry."
            )
            return AllocationResult(
                success=False,
                message=f"Invalid vehicle type '{raw_vehicle_type}'. Choose from {', '.join(VALID_VEHICLE_TYPES)}.",
                rules_fired=rules_fired,
            )

        # Rule 3: Prevent duplicate active parking
        existing = self._find_slot_by_vehicle(plate)
        if existing is not None:
            rules_fired.append(
                f"R3: IF vehicle already parked (at {existing.slot_id}) THEN deny duplicate allocation."
            )
            self._log(f"DENY: Duplicate entry attempt for {plate} (already in {existing.slot_id}).")
            return AllocationResult(
                success=False,
                message=f"Vehicle {plate} is already parked in slot {existing.slot_id}.",
                slot=existing,
                rules_fired=rules_fired,
            )

        # Rule 4: Check overall lot capacity
        if self.get_summary()["vacant"] == 0:
            rules_fired.append("R4: IF vacant_slots == 0 THEN reject entry (Lot FULL).")
            self._log(f"DENY: Lot FULL. Could not park {plate} ({vtype}).")
            return AllocationResult(
                success=False,
                message="Parking lot is completely FULL. No slots available.",
                rules_fired=rules_fired,
            )

        # Rule 5: Exact-type first-available search
        rules_fired.append(
            f"R5: IF vacant slots exist THEN search nearest VACANT {vtype} slot."
        )
        search_trace.append(f"  [Search Pass 1: exact match '{vtype}']")
        slot, pass_trace = self.search_suitable_slot(vtype, vtype)
        search_trace.extend(pass_trace)

        # Rule 6: Fallback rules when preferred slot type is full
        if slot is None:
            fallbacks = FALLBACK_RULES.get(vtype, ())
            for fb_type in fallbacks:
                rules_fired.append(
                    f"R6: IF no VACANT {vtype} slot THEN apply fallback rule ({vtype} -> {fb_type})."
                )
                search_trace.append(f"  [Search Pass: fallback '{fb_type}']")
                slot, fb_trace = self.search_suitable_slot(vtype, fb_type)
                search_trace.extend(fb_trace)
                if slot is not None:
                    break

        if slot is None:
            if vtype == "BIKE":
                rules_fired.append(
                    "R7: IF BIKE slots full THEN reject (BIKEs do not occupy CAR/EV/ACCESSIBLE slots)."
                )
                reason = f"No vacant BIKE slot available for {plate}."
            else:
                rules_fired.append(
                    "R7: IF no compatible slot found (ACCESSIBLE slots reserved) THEN reject entry."
                )
                reason = (
                    f"No compatible vacant slot available for {vtype} {plate}. "
                    f"(Remaining slots may be reserved for ACCESSIBLE/BIKE.)"
                )
            self._log(f"DENY: No suitable slot for {plate} ({vtype}).")
            return AllocationResult(
                success=False,
                message=reason,
                rules_fired=rules_fired,
                search_trace=search_trace,
            )

        # Rule 8: Commit state transition VACANT -> OCCUPIED
        slot.occupy(plate, vtype)
        rules_fired.append(
            f"R8: IF suitable slot {slot.slot_id} found THEN allocate & set state to OCCUPIED."
        )
        self._log(
            f"ALLOCATE: {plate} ({vtype}) -> {slot.slot_id} ({slot.zone}, {slot.slot_type}, {slot.distance_m}m)."
        )
        return AllocationResult(
            success=True,
            message=f"Allocated slot {slot.slot_id} ({slot.zone}, {slot.slot_type}, {slot.distance_m}m from entrance) to {plate}.",
            slot=slot,
            rules_fired=rules_fired,
            search_trace=search_trace,
        )

    def release_vehicle(self, identifier: str) -> AllocationResult:
        """
        Release a parked vehicle by either slot ID (e.g. P03) or vehicle plate
        (e.g. KA05MN4421), apply billing rule, and update state OCCUPIED -> VACANT.
        """
        rules_fired: List[str] = []
        cleaned = identifier.strip()
        if not cleaned:
            rules_fired.append("E1: IF exit identifier is empty THEN reject request.")
            return AllocationResult(
                success=False,
                message="Please enter a valid Slot ID or Vehicle Number.",
                rules_fired=rules_fired,
            )

        slot = self._find_slot_by_id(cleaned)
        if slot is None:
            slot = self._find_slot_by_vehicle(cleaned)

        if slot is None:
            rules_fired.append("E2: IF slot/vehicle not found THEN report error.")
            return AllocationResult(
                success=False,
                message=f"No slot or parked vehicle matched '{cleaned}'.",
                rules_fired=rules_fired,
            )

        if slot.is_vacant:
            rules_fired.append(f"E3: IF slot {slot.slot_id} is already VACANT THEN no update needed.")
            return AllocationResult(
                success=False,
                message=f"Slot {slot.slot_id} is already VACANT.",
                slot=slot,
                rules_fired=rules_fired,
            )

        plate, vtype, entry_time = slot.vacate()
        exit_time = datetime.now()
        elapsed_seconds = (exit_time - (entry_time or exit_time)).total_seconds()
        duration_minutes = max(1, int(math.ceil(elapsed_seconds / 60)))
        fee = self.calculate_fee(vtype or "CAR", duration_minutes)

        rules_fired.append(
            f"E4: IF vehicle {plate} exits {slot.slot_id} THEN update state OCCUPIED -> VACANT."
        )
        rules_fired.append(
            f"E5: IF duration={duration_minutes}m and type={vtype} THEN fee = Rs. {fee} "
            f"(rate Rs. {HOURLY_RATES.get(vtype or 'CAR', 30)}/hr, min 1 hr)."
        )
        self._log(
            f"EXIT: {plate} ({vtype}) left {slot.slot_id} -> VACANT (Duration: {duration_minutes}m, Fee: Rs. {fee})."
        )
        return AllocationResult(
            success=True,
            message=f"Vehicle {plate} exited slot {slot.slot_id}. Slot is now VACANT.",
            slot=slot,
            rules_fired=rules_fired,
            fee=fee,
            duration_minutes=duration_minutes,
        )


# ---------------------------------------------------------------------------
# DISPLAY / CLI HELPERS
# ---------------------------------------------------------------------------

def print_banner(title: str) -> None:
    line = "=" * 72
    print(f"\n{line}")
    print(f"  {title}")
    print(line)


def display_parking_lot(system: SmartParkingSystem) -> None:
    """Display visual slot grid, detailed state table, and availability stats."""
    summary = system.get_summary()
    occupancy_pct = (summary["occupied"] / summary["total"]) * 100

    print_banner("PARKING LOT AVAILABILITY & STATE")

    # Visual Grid grouped by zone (4 slots per row)
    zones = ("Zone A", "Zone B", "Zone C")
    print("  [ENTRANCE]  -->  (Distance increases P01 -> P12)\n")
    for zone in zones:
        zone_slots = [s for s in system.slots if s.zone == zone]
        border = "  +" + "----------------+" * len(zone_slots)
        row_top = f"  |"
        row_mid = f"  |"
        row_bot = f"  |"
        for s in zone_slots:
            tag = "[OCC]" if not s.is_vacant else "[   ]"
            plate_label = s.vehicle_number[:14] if s.vehicle_number else "VACANT"
            row_top += f" {s.slot_id} {tag:<10} |"
            row_mid += f" {s.slot_type:<14} |"
            row_bot += f" {plate_label:<14} |"
        print(f"  {zone}:")
        print(border)
        print(row_top)
        print(row_mid)
        print(row_bot)
        print(border)

    # Summary bar
    print(
        f"\n  Summary -> Total: {summary['total']} | "
        f"Vacant: {summary['vacant']} | "
        f"Occupied: {summary['occupied']} | "
        f"Occupancy: {occupancy_pct:.1f}%"
    )

    # Detailed state table
    print("\n  " + "-" * 68)
    print(
        f"  {'Slot':<6} {'Zone':<8} {'Dist':<6} {'Type':<12} "
        f"{'Status':<10} {'Vehicle':<14} {'V-Type':<10}"
    )
    print("  " + "-" * 68)
    for s in system.slots:
        vehicle = s.vehicle_number or "-"
        vtype = s.vehicle_type or "-"
        print(
            f"  {s.slot_id:<6} {s.zone:<8} {str(s.distance_m) + 'm':<6} "
            f"{s.slot_type:<12} {s.status:<10} {vehicle:<14} {vtype:<10}"
        )
    print("  " + "-" * 68)


def print_result(result: AllocationResult) -> None:
    """Display decision trace, rules fired, search steps, and final outcome."""
    if result.search_trace:
        print("\n  --- Search Trace ---")
        for step in result.search_trace:
            print(step)
    if result.rules_fired:
        print("\n  --- Rules Applied ---")
        for rule in result.rules_fired:
            print(f"  * {rule}")
    status_label = "SUCCESS" if result.success else "NOT COMPLETED"
    print(f"\n  [{status_label}] {result.message}")
    if result.fee is not None and result.duration_minutes is not None:
        print(
            f"  Parking Duration: {result.duration_minutes} min | "
            f"Amount Due: Rs. {result.fee}"
        )


def display_state_vector_and_log(system: SmartParkingSystem) -> None:
    print_banner("STATE VECTOR & ACTIVITY LOG")
    vector = system.get_state_vector()
    slot_ids = [s.slot_id for s in system.slots]
    print("  Slots        :", " ".join(f"{sid:<4}" for sid in slot_ids))
    print("  State Vector :", " ".join(f"{bit:<4}" for bit in vector))
    print("  Legend       : 0 = VACANT, 1 = OCCUPIED")
    print("\n  Recent Activity Log:")
    if not system.activity_log:
        print("  (No events yet.)")
    else:
        for entry in system.activity_log[-15:]:
            print(f"  {entry}")


def prompt_vehicle_type() -> str:
    print("\n  Select Vehicle Type:")
    print("    1. CAR         (Rs. 30/hr)")
    print("    2. EV          (Rs. 40/hr)")
    print("    3. BIKE        (Rs. 10/hr)")
    print("    4. ACCESSIBLE  (Rs. 15/hr)")
    mapping = {"1": "CAR", "2": "EV", "3": "BIKE", "4": "ACCESSIBLE"}
    choice = input("  Enter choice (1-4 or type name): ").strip().upper()
    return mapping.get(choice, choice)


# ---------------------------------------------------------------------------
# DEMO MODE
# ---------------------------------------------------------------------------

def run_demo() -> None:
    """Runs an end-to-end automated walkthrough of all assignment requirements."""
    system = SmartParkingSystem(preload_sample=True)
    print_banner("AI-BASED SMART PARKING SYSTEM - AUTOMATED DEMO")
    display_parking_lot(system)

    print_banner("DEMO STEP 1: Search for First Available Slot (Any Type)")
    first_slot, trace = system.find_first_available_slot()
    for step in trace:
        print(step)
    if first_slot:
        print(
            f"\n  Result: First available slot is {first_slot.slot_id} "
            f"({first_slot.zone}, {first_slot.slot_type}, {first_slot.distance_m}m)."
        )

    demo_arrivals = [
        ("KA01EV9001", "EV"),
        ("KA04XY7788", "CAR"),
        ("KA09BK5151", "BIKE"),
        ("KA04XY7788", "CAR"),  # Duplicate check rule test
    ]
    for idx, (plate, vtype) in enumerate(demo_arrivals, start=2):
        print_banner(f"DEMO STEP {idx}: Incoming Vehicle {plate} ({vtype})")
        res = system.allocate_vehicle(plate, vtype)
        print_result(res)

    print_banner("DEMO STEP 6: Vehicle Exit by Plate (KA05MN4421 from P03)")
    exit_res = system.release_vehicle("KA05MN4421")
    print_result(exit_res)

    print_banner("DEMO STEP 7: Next Car Reuses Freed Slot P03")
    reuse_res = system.allocate_vehicle("KA01NEW2026", "CAR")
    print_result(reuse_res)

    display_parking_lot(system)
    display_state_vector_and_log(system)


# ---------------------------------------------------------------------------
# INTERACTIVE MENU
# ---------------------------------------------------------------------------

def run_interactive() -> None:
    system = SmartParkingSystem(preload_sample=True)
    print_banner("AI-BASED SMART PARKING SYSTEM (BATCH 15)")
    print("  12 slots initialized (P01-P12) with 4 sample vehicles pre-parked.")

    while True:
        print("\n  ---------------- MENU ----------------")
        print("  1. Display Parking Lot Availability")
        print("  2. Park Vehicle (Auto-Search & Allocate)")
        print("  3. Search First Available Slot (Any Type)")
        print("  4. Exit Vehicle (Release Slot & Bill)")
        print("  5. View State Vector & Activity Log")
        print("  6. Run Automated Demo")
        print("  7. Reset All Slots to VACANT")
        print("  0. Quit")
        print("  --------------------------------------")

        try:
            choice = input("  Enter your choice: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n  Exiting Smart Parking System. Goodbye!")
            break

        if choice == "1":
            display_parking_lot(system)
        elif choice == "2":
            try:
                plate = input("  Enter Vehicle Number (e.g. KA01AB1234): ")
                vtype = prompt_vehicle_type()
            except (EOFError, KeyboardInterrupt):
                print("\n  Cancelled.")
                continue
            result = system.allocate_vehicle(plate, vtype)
            print_result(result)
        elif choice == "3":
            print_banner("FIRST AVAILABLE SLOT SEARCH (LINEAR / DISTANCE ORDER)")
            slot, trace = system.find_first_available_slot()
            for step in trace:
                print(step)
            if slot:
                print(
                    f"\n  [FOUND] First vacant slot: {slot.slot_id} "
                    f"({slot.zone}, {slot.slot_type}, {slot.distance_m}m from entrance)."
                )
            else:
                print("\n  [FULL] No vacant parking slots found.")
        elif choice == "4":
            try:
                identifier = input("  Enter Slot ID (e.g. P03) or Vehicle Number: ")
            except (EOFError, KeyboardInterrupt):
                print("\n  Cancelled.")
                continue
            result = system.release_vehicle(identifier)
            print_result(result)
        elif choice == "5":
            display_state_vector_and_log(system)
        elif choice == "6":
            run_demo()
        elif choice == "7":
            system.reset_all_slots()
            print("\n  [DONE] All 12 slots have been reset to VACANT.")
        elif choice == "0":
            print("\n  Exiting Smart Parking System. Goodbye!")
            break
        else:
            print("  Invalid option. Please enter a number from 0 to 7.")


if __name__ == "__main__":
    if "--demo" in sys.argv:
        run_demo()
    else:
        run_interactive()
