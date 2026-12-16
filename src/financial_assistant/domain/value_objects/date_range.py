from dataclasses import dataclass
from datetime import date

from ..exceptions import InvalidDateRangeError


@dataclass(frozen=True)
class DateRange:
    start_date: date
    end_date: date

    def __post_init__(self):
        if self.start_date > self.end_date:
            raise InvalidDateRangeError("Start date cannot be after end date.")

    def contains(self, target_date: date) -> bool:
        return self.start_date <= target_date <= self.end_date
