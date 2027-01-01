"""Times without readings, so that our technicians know where to look."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from fieldlog.log import FieldLog
from fieldlog.units import minutes


def find_gaps(log: FieldLog, sensor_id: str, day: date) -> list[tuple[datetime, datetime]]:
    """Start and end of each gap of a day, earliest first.

    A gap is a time without readings that is more than twice as long as normal for this sensor.
    The day goes from midnight to midnight, so there can be a gap before the first reading and
    one after the last.
    """
    allowed = timedelta(minutes=2 * minutes(log.sensor(sensor_id).every))
    midnight = datetime.combine(day, time())
    marks = [midnight, *(reading.at for reading in log.readings(sensor_id, day)), midnight + timedelta(days=1)]
    gaps = []
    for index in range(1, len(marks) - 1):
        start, end = marks[index - 1], marks[index]
        if end - start > allowed:
            gaps.append((start, end))
    return gaps
