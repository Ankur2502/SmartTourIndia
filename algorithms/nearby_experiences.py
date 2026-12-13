"""Discover spatially and temporally plausible insertions, not approved visits."""
from dataclasses import dataclass
from algorithms.free_time import FreeSlot, detect_free_time
from core.data_loader import load_city
from services.routing import build_matrices

@dataclass(frozen=True)
class ExperienceCandidate:
    slot: FreeSlot
    activity_id: str
    location_id: str
    duration: int
    inbound_minutes: int
    outbound_minutes: int
    additional_travel_minutes: int
    earliest_start: int
    latest_start: int
    remaining_slack_minutes: int


def discover_candidates(trip, visits, catalogue=None, matrices=None,
                        min_minutes=30, max_extra_travel=30):
    """Return independent candidate insertions, excluding all selected IDs.

    Start bounds reflect travel only; opening hours, seasonal availability,
    diet, budget, weather and comfort must be checked in the next stage.
    Candidates are not mutually compatible and must not be auto-inserted.
    """
    if max_extra_travel is not None and (type(max_extra_travel) is not int or max_extra_travel < 0):
        raise ValueError('max_extra_travel must be a nonnegative integer or None')
    visits = list(visits)
    catalogue = catalogue if catalogue is not None else load_city(trip.city)
    matrices = matrices if matrices is not None else build_matrices(catalogue[0], trip.mode)
    slots = detect_free_time(trip, visits, catalogue, matrices, min_minutes)
    excluded = set(trip.selected) | {v.activity_id for v in visits}
    travel = matrices['minutes']
    result = []
    for slot in slots:
        for aid, activity in sorted(catalogue[1].items()):
            if aid in excluded:
                continue
            duration = activity.recommended_duration
            for lid in sorted(set(activity.location_ids)):
                inbound = travel[slot.origin][lid]
                outbound = travel[lid][slot.destination]
                extra = inbound + outbound - slot.direct_travel_minutes
                if max_extra_travel is not None and extra > max_extra_travel:
                    continue
                earliest = slot.start + inbound
                latest = slot.end - outbound - duration
                if earliest > latest:
                    continue
                result.append(ExperienceCandidate(slot, aid, lid, duration, inbound,
                    outbound, extra, earliest, latest, latest-earliest))
    return result
