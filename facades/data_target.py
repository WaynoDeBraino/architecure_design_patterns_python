from adapters.database import DatabaseAdapter
from adapters.macros import MacrosAdapter


class DataTargetFacade:
    """One entry point to the two things the routes reach outside the app:
    the JSON store and the macros service. It only passes calls on to the
    adapter that owns them. The rules stay in the routes."""

    def __init__(self, macros=None, database=None):
        self._macros = macros or MacrosAdapter()
        self._database = database or DatabaseAdapter()

    def get_targets(self, profile, level):
        return self._macros.targets(profile, level)

    def get_activities(self):
        return self._database.get_activities()

    def save_activities(self, activities):
        self._database.save_activities(activities)

    def get_logs(self):
        return self._database.get_logs()

    def save_logs(self, logs):
        self._database.save_logs(logs)

    def get_notices(self):
        return self._database.get_notices()

    def save_notices(self, notices):
        self._database.save_notices(notices)

    def get_user(self):
        return self._database.get_user()

    def save_user(self, user):
        self._database.save_user(user)
