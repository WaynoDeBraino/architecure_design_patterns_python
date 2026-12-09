import json
from dataclasses import asdict, is_dataclass

from factories.records import (
    create_activity_records,
    create_log_records,
    create_notice_records,
    create_user_records,
)

ACTIVITIES_PATH = "data/activities.json"
LOGS_PATH = "data/logs.json"
NOTICES_PATH = "data/notices.json"
USER_PATH = "data/user.json"


class DatabaseAdapterError(Exception):
    """The failure the target promised: the JSON store could not be read or written."""


class DatabaseAdapter:
    """Target: the app's records in, the app's records out.
    Adaptee: the JSON files under data/. Paths, JSON text and asdict stay in here."""

    def get_activities(self):
        return create_activity_records(self._read(ACTIVITIES_PATH))

    def save_activities(self, activities):
        self._write(ACTIVITIES_PATH, activities)

    def get_logs(self):
        try:
            return create_log_records(self._read(LOGS_PATH))
        except DatabaseAdapterError:
            return []

    def save_logs(self, logs):
        self._write(LOGS_PATH, logs)

    def get_notices(self):
        try:
            return create_notice_records(self._read(NOTICES_PATH))
        except DatabaseAdapterError:
            return []

    def save_notices(self, notices):
        self._write(NOTICES_PATH, notices)

    def get_user(self):
        try:
            stored_user = self._read(USER_PATH)
        except DatabaseAdapterError:
            return None
        if not isinstance(stored_user, dict):
            stored_user = {}
        return create_user_records(stored_user)[0]

    def save_user(self, user):
        self._write(USER_PATH, user)

    def _read(self, path):
        try:
            file = open(path, "r")
            data = json.loads(file.read())
            file.close()
            return data
        except Exception as err:
            print("could not read", path, err)
            raise DatabaseAdapterError("could not read " + path) from err

    def _write(self, path, value):
        if isinstance(value, list):
            value = [asdict(item) if is_dataclass(item) else item for item in value]
        elif is_dataclass(value):
            value = asdict(value)
        try:
            file = open(path, "w")
            file.write(json.dumps(value, indent=2))
            file.close()
        except Exception as err:
            print("could not write", path, err)
            raise DatabaseAdapterError("could not write " + path) from err
