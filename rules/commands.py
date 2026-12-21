from datetime import datetime

from factories.records import create_log_row
from models.const import TIME_FORMAT
from models.data import GoalReached, LoggedSession, UndoneLog
from models.enums import Period


class LogSessionCommand:
    """Append one log row and build the notices. It changes the lists it was
    given and returns them. The route writes them."""

    def __init__(self, service, activity_type, minutes):
        self.service = service
        self.activity_type = activity_type
        self.minutes = minutes
        self.entry = None

    def execute(self, activities, logs, notices):
        calories = self.service.calculate_calories(
            activities, self.activity_type, self.minutes
        )
        if calories is None:
            return None

        now = datetime.now()
        self.entry = create_log_row(
            self.activity_type, self.minutes, now.strftime(TIME_FORMAT)
        )
        logs.append(self.entry)

        window = self.service.resolve_period_window(Period.WEEK, now)
        week_total, _ = self.service.sum_burned_calories(
            activities, logs, window.start, window.end
        )

        outcome = self.service.build_notices(self.entry, calories, week_total)
        notices.extend(outcome.notices)
        return LoggedSession(
            self.entry,
            calories,
            week_total,
            logs,
            notices,
            isinstance(outcome, GoalReached),
        )


class UndoLogCommand:
    """Remove the last log row. Notices are not touched."""

    def __init__(self):
        self.removed = None

    def execute(self, logs):
        if len(logs) == 0:
            return None
        self.removed = logs.pop()
        return UndoneLog(self.removed, logs)
