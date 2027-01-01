"""Bookings of the rooms that we share: the laundry room, the workshop and the guest flat."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from notify.notices import Notice
from notify.outbox import Delivery, Outbox
from notify.people import Person


@dataclass
class Booking:
    room: str
    starts: datetime
    person: Person
    queue: list[Person] = field(default_factory=list)  # Would take the room if it became free.


def remind(outbox: Outbox, bookings: list[Booking], at: datetime) -> list[str]:
    """Reminds people whose booking starts within the next hour.

    Returns the ids of the people it has reminded, earliest booking first.
    """
    reminded = []
    for booking in sorted(bookings, key=lambda booking: booking.starts):
        devices = tuple(booking.person.devices)
        if devices and at < booking.starts <= at + timedelta(hours=1):
            notice = Notice("bookings", f"{booking.room} at {booking.starts:%H:%M}", "Do you still need it?")
            content = {"title": notice.title, "text": notice.text, "button": "Cancel"}
            outbox.put(Delivery("push", devices, content, at))
            reminded.append(booking.person.id)
    return reminded


def pass_on(outbox: Outbox, booking: Booking, at: datetime) -> str | None:
    """After a cancellation, the first person in the queue gets the room and is told so.

    Returns the id of that person, or None if the queue is empty.
    """
    if not booking.queue:
        return None
    booking.person = booking.queue.pop(0)
    if booking.person.devices:
        notice = Notice("bookings", f"{booking.room} is yours", f"It is free from {booking.starts:%H:%M} on.")
        content = {"title": notice.title, "text": notice.text, "button": "No, thanks"}
        outbox.put(Delivery("push", tuple(booking.person.devices), content, at))
    return booking.person.id
