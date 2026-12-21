from datetime import timedelta

from models.data import PeriodWindow
from models.enums import Period


class DayPeriodStrategy:
    def window(self, now):
        return PeriodWindow(Period.DAY, now - timedelta(days=1), now)

    def weekly(self, total):
        return total * 7


class WeekPeriodStrategy:
    def window(self, now):
        return PeriodWindow(Period.WEEK, now - timedelta(days=7), now)

    def weekly(self, total):
        return total


class MonthPeriodStrategy:
    def window(self, now):
        return PeriodWindow(Period.MONTH, now - timedelta(days=30), now)

    def weekly(self, total):
        return int(round(total * 7 / 30))
