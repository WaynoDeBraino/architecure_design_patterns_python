import json
import urllib.parse
import urllib.request
from dataclasses import asdict

from factories.records import create_macros_query, create_macros_targets
from models.enums import ActivityLevel

MACROS_URL = "https://calorieapiadmin.com/api/v1/public/calc/macros"
USER_AGENT = "calorie-lab/1.0"

# The macros service does not know the app's lifestyle names.
ACTIVITY_FOR_API = {
    ActivityLevel.NOT_ACTIVE: "sedentary",
    ActivityLevel.LITTLE_ACTIVITY: "lightly_active",
    ActivityLevel.MODERATE: "moderately_active",
    ActivityLevel.ACTIVE: "very_active",
    ActivityLevel.VERY_ACTIVE: "extra_active",
}


class MacrosError(Exception):
    """The failure the target promised: the macros service could not answer."""


class MacrosAdapter:
    """Target: daily targets for a profile and a lifestyle name.
    Adaptee: the macros HTTP API."""

    def targets(self, profile, level):
        activity = ACTIVITY_FOR_API[level]
        query = create_macros_query(
            profile.age,
            profile.gender,
            profile.weight_kg,
            profile.height_cm,
            activity,
            profile.goal,
        )
        url = MACROS_URL + "?" + urllib.parse.urlencode(asdict(query))
        print("calling", url)

        try:
            outgoing = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            remote = urllib.request.urlopen(outgoing, timeout=10)
            payload = json.loads(remote.read().decode())
            remote.close()
            if not isinstance(payload, dict) or "daily_targets" not in payload:
                raise ValueError("unexpected body")
        except Exception as err:
            print("macros api failed", err)
            raise MacrosError("could not load daily targets") from err

        return create_macros_targets(
            activity,
            payload.get("bmr"),
            payload.get("tdee"),
            payload.get("daily_targets"),
        )
