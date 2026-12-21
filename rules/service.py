from datetime import datetime

from factories.records import (
    burned_calories,
    create_activity_logged,
    create_calories_log,
    create_weekly_goal_reached,
)
from models.const import (
    LIFESTYLE_ACTIVITY,
    MIN_CAL_PER_WEEK,
    TIME_FORMAT,
    WEEKLY_GOAL_CALORIES,
)
from models.data import GoalReached, UnderGoal
from models.enums import ActivityLevel, Gender, Period
from rules.commands import LogSessionCommand, UndoLogCommand
from rules.strategies import (
    DayPeriodStrategy,
    MonthPeriodStrategy,
    WeekPeriodStrategy,
)


class BusinessRulesService:
    """The business rules of the app. It works on the lists it is given: it
    opens no file, does not call the facade and chooses no HTTP status."""

    def __init__(self):
        self._period_strategies = {
            Period.DAY: DayPeriodStrategy(),
            Period.WEEK: WeekPeriodStrategy(),
            Period.MONTH: MonthPeriodStrategy(),
        }

    def resolve_period_window(self, period, now=None):
        strategy = self._period_strategies.get(period)
        if strategy is None:
            return None
        moment = datetime.now() if now is None else now
        return strategy.window(moment)

    def scale_weekly_calories(self, period, total):
        return self._period_strategies[period].weekly(total)

    def sum_burned_calories(self, activities, logs, start, end, announce_unknown=False):
        total = 0
        matched = []
        for item in logs:
            when = datetime.strptime(item.logged_at, TIME_FORMAT)
            if when < start or when > end:
                continue

            per_hour = self._per_hour(activities, item.type)
            if per_hour is None:
                if announce_unknown:
                    print("skipping unknown activity", item.type)
                continue

            burned = burned_calories(per_hour, float(item.minutes))
            total = total + burned
            matched.append(
                create_calories_log(item.type, item.minutes, item.logged_at, burned)
            )
        return total, matched

    def choose_lifestyle(self, weekly_calories, gender):
        level = ActivityLevel.NOT_ACTIVE
        for name in ActivityLevel:
            band = LIFESTYLE_ACTIVITY[name][Gender(gender)]
            if weekly_calories >= band[MIN_CAL_PER_WEEK]:
                level = name
        return level

    def calculate_calories(self, activities, activity_type, minutes):
        per_hour = self._per_hour(activities, activity_type)
        if per_hour is None:
            return None
        return burned_calories(per_hour, minutes)

    def build_notices(self, entry, calories, week_total):
        notices = [
            create_activity_logged(entry.type, entry.minutes, calories, entry.logged_at)
        ]
        if week_total >= WEEKLY_GOAL_CALORIES:
            print("weekly goal reached", week_total)
            notices.append(create_weekly_goal_reached(week_total, entry.logged_at))
            return GoalReached(notices)
        return UnderGoal(notices)

    def log_session(self, activities, logs, notices, activity_type, minutes):
        command = LogSessionCommand(self, activity_type, minutes)
        return command.execute(activities, logs, notices)

    def undo_last(self, logs):
        return UndoLogCommand().execute(logs)

    def _per_hour(self, activities, name):
        for row in activities:
            if row.name == name:
                return row.calories_per_60_min
        return None
