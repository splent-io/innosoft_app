"""Calendar layout for the edition's published programme (local event times).

Keep the feature's events as the source of truth. Each distinct start/end is
a grid boundary; overlapping activities in one room get separate lanes.
"""

import re


# Stands open on every day of the edition get their own section instead of
# being repeated in each day. Stands that belong to one day keep their slot:
# the school's own "Stands Innosoft" and ARUS (only on Thursday, per the
# programme spreadsheet). The ecological gymkhana is a competition, not a stand.
STAND_KIND = "stand"
DAY_BOUND_STANDS = re.compile(r"^stands innosoft\b|\barus\b", re.IGNORECASE)


def is_edition_stand(event):
    return (
        event.kind or ""
    ).strip().casefold() == STAND_KIND and not DAY_BOUND_STANDS.search(
        (event.title or "").strip()
    )


def split_stands(programme):
    """Return the programme without the edition-wide stands, and those stands.

    A stand entered once per day appears once in the stands section.
    """
    days, stands, seen = [], [], set()
    for day in programme:
        events = []
        for event in day["events"]:
            if not is_edition_stand(event):
                events.append(event)
                continue
            key = (event.title or "").strip().casefold()
            if key not in seen:
                seen.add(key)
                stands.append(event)
        if events:
            days.append({**day, "events": events})
    stands.sort(key=lambda event: (event.title or "").casefold())
    return days, stands


def _minutes(value):
    return value.hour * 60 + value.minute


def calendar_days(programme):
    days = []
    for day in programme:
        timed, untimed = [], []
        for event in day["events"]:
            start = event.starts_at
            if not start or (start.hour == start.minute == 0 and not event.ends_at):
                untimed.append(event)
                continue
            first = _minutes(start)
            end = event.ends_at
            # Missing ends occupy a single boundary interval, explicitly
            # labelled in the template rather than inventing a duration.
            midnight = start.replace(hour=0, minute=0, second=0, microsecond=0)
            last = (
                min(1440, int((end - midnight).total_seconds() // 60))
                if end and end > start
                else None
            )
            timed.append({"event": event, "start": first, "end": last})

        boundaries = sorted(
            {
                value
                for item in timed
                for value in (item["start"], item["end"])
                if value is not None
            }
        )
        if timed:
            # Give an activity without a recorded end a visible final slot.
            if max(item["start"] for item in timed) == boundaries[-1]:
                boundaries.append(boundaries[-1] + 30)
        rows = {minute: index + 2 for index, minute in enumerate(boundaries)}
        rooms, column = [], 2
        room_names = {item["event"].room or "" for item in timed}

        def room_order(room):
            first = min(
                item["start"] for item in timed if (item["event"].room or "") == room
            )
            return first, room.casefold()

        for room in sorted(room_names, key=room_order):
            entries = sorted(
                (item for item in timed if (item["event"].room or "") == room),
                key=lambda item: item["start"],
            )
            lanes = []
            for item in entries:
                end = item["end"] or next(
                    value for value in boundaries if value > item["start"]
                )
                lane = next(
                    (i for i, until in enumerate(lanes) if until <= item["start"]),
                    len(lanes),
                )
                if lane == len(lanes):
                    lanes.append(end)
                else:
                    lanes[lane] = end
                item.update(
                    column=column + lane, row=rows[item["start"]], stop=rows[end]
                )
            rooms.append({"name": room, "column": column, "span": len(lanes)})
            column += len(lanes)
        days.append(
            {
                "date": day["date"],
                "events": timed,
                "untimed": untimed,
                "rooms": rooms,
                "columns": column - 2,
                "times": [
                    {"label": f"{value // 60:02d}:{value % 60:02d}", "row": rows[value]}
                    for value in boundaries[:-1]
                ],
            }
        )
    return days
