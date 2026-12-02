from datetime import datetime, timedelta

from adapters.macros import MacrosAdapter, MacrosError
from factories.records import (
    burned_calories,
    create_activity_records,
    create_log_records,
    create_targets_response,
    create_user_records,
)
from models.const import LIFESTYLE_ACTIVITY, MIN_CAL_PER_WEEK
from models.enums import ActivityLevel, Gender, Period
from storage.json_files import read_json

TIME_FORMAT = "%Y-%m-%dT%H:%M:%S"


class TargetsError(Exception):
    """A failure the caller must see: the route turns it into an error response."""

    def __init__(self, message, status):
        super().__init__(message)
        self.message = message
        self.status = status


class TargetsFacade:
    """One operation, daily targets for a period. It calls the subsystem steps
    in order: window, profile, burned calories, lifestyle, adapter."""

    def __init__(self, adapter=None):
        self.adapter = adapter or MacrosAdapter()

    def daily_targets(self, incoming):
        now = datetime.now()
        start = self._window_start(incoming.period, now)
        user = self._read_user()
        total = self._burned_calories(start, now)
        weekly_calories = self._weekly_calories(incoming.period, total)
        level = self._choose_lifestyle(weekly_calories, user.gender)

        try:
            result = self.adapter.targets(user, level)
        except MacrosError as err:
            raise TargetsError(str(err), 502) from err

        return create_targets_response(
            incoming.period, total, weekly_calories, level, result
        )

    def _window_start(self, period, now):
        if period == Period.DAY:
            return now - timedelta(days=1)
        if period == Period.WEEK:
            return now - timedelta(days=7)
        if period == Period.MONTH:
            return now - timedelta(days=30)
        raise TargetsError("period must be day, week or month", 400)

    def _read_user(self):
        try:
            stored_user = read_json("data/user.json")
        except Exception as err:
            print("could not read user", err)
            raise TargetsError("user is not saved", 400) from err

        for key in ("age", "gender", "weight_kg", "height_cm", "goal"):
            if key not in stored_user:
                raise TargetsError("saved user is missing details", 400)

        user = create_user_records(stored_user)[0]
        if user.gender not in (Gender.MALE, Gender.FEMALE):
            raise TargetsError("saved user gender is not supported", 400)
        return user

    def _burned_calories(self, start, now):
        try:
            log_records = create_log_records(read_json("data/logs.json"))
        except Exception as err:
            print("could not read logs", err)
            log_records = []

        activity_records = create_activity_records(read_json("data/activities.json"))

        total = 0
        for item in log_records:
            when = datetime.strptime(item.logged_at, TIME_FORMAT)
            if when < start or when > now:
                continue

            per_hour = None
            for row in activity_records:
                if row.name == item.type:
                    per_hour = row.calories_per_60_min
                    break

            if per_hour is None:
                print("skipping unknown activity", item.type)
                continue

            total = total + burned_calories(per_hour, float(item.minutes))
        return total

    def _weekly_calories(self, period, total):
        if period == Period.DAY:
            return total * 7
        if period == Period.WEEK:
            return total
        return int(round(total * 7 / 30))

    def _choose_lifestyle(self, weekly_calories, gender):
        level = ActivityLevel.NOT_ACTIVE
        for name in ActivityLevel:
            band = LIFESTYLE_ACTIVITY[name][Gender(gender)]
            if weekly_calories >= band[MIN_CAL_PER_WEEK]:
                level = name
        return level
