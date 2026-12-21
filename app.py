from dataclasses import asdict
from datetime import datetime, timedelta

from flask import Flask, jsonify, request

from adapters.macros import MacrosError
from builders.calories_response import CaloriesResponseBuilder
from decorators.request_log import request_log
from facades.data_target import DataTargetFacade
from factories.records import (
    burned_calories,
    create_activity_logged,
    create_activity_record,
    create_activity_request,
    create_activity_response,
    create_error,
    create_log_request,
    create_log_response,
    create_log_row,
    create_period_request,
    create_request_stats_response,
    create_targets_response,
    create_user_profile_response,
    create_user_request,
    create_weekly_goal_reached,
)
from models.const import CAL_PER_HOUR
from models.enums import Gender
from rules.service import BusinessRulesService
from singleton.requests import Requests

app = Flask(__name__)
data = DataTargetFacade()
business_rules = BusinessRulesService()


def fail(message, status):
    return jsonify(asdict(create_error(message))), status


@app.route("/log", methods=["POST"])
@request_log
def log_activity():
    print("got a log request")
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return fail("body must be a json object", 400)

    activity_type = body.get("type")
    minutes = body.get("minutes")
    if activity_type is None or minutes is None:
        return fail("type and minutes are required", 400)

    try:
        minutes = float(minutes)
    except (TypeError, ValueError):
        return fail("minutes must be a number", 400)

    if minutes <= 0:
        return fail("minutes must be greater than 0", 400)

    if minutes == int(minutes):
        minutes = int(minutes)

    incoming = create_log_request(activity_type, minutes)

    activity_records = data.get_activities()

    found = None
    for row in activity_records:
        if row.name == incoming.type:
            found = row
            break

    if found is None:
        return fail("unknown activity", 400)

    calories = burned_calories(found.calories_per_60_min, incoming.minutes)

    log_records = data.get_logs()

    entry = create_log_row(
        incoming.type, incoming.minutes, datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    )
    log_records.append(entry)

    data.save_logs(log_records)

    print("saved", entry, "burned", calories)

    week_start = datetime.now() - timedelta(days=7)
    week_total = 0
    for item in log_records:
        when = datetime.strptime(item.logged_at, "%Y-%m-%dT%H:%M:%S")
        if when < week_start or when > datetime.now():
            continue
        per_hour = None
        for row in activity_records:
            if row.name == item.type:
                per_hour = row.calories_per_60_min
                break
        if per_hour is None:
            continue
        week_total = week_total + burned_calories(per_hour, float(item.minutes))

    notice_records = data.get_notices()

    notice_records.append(
        create_activity_logged(entry.type, entry.minutes, calories, entry.logged_at)
    )
    if week_total >= 500:
        notice_records.append(create_weekly_goal_reached(week_total, entry.logged_at))
        print("weekly goal reached", week_total)

    data.save_notices(notice_records)

    response = create_log_response(entry, calories, week_total, 500, week_total >= 500)
    return jsonify(asdict(response)), 201


@app.route("/log/undo", methods=["POST"])
@request_log
def undo_log():
    print("undo last log")
    log_records = data.get_logs()

    if len(log_records) == 0:
        return fail("nothing to undo", 400)

    removed = log_records.pop()
    data.save_logs(log_records)
    print("undid", removed)
    return jsonify(asdict(removed)), 200


@app.route("/notices", methods=["GET"])
@request_log
def list_notices():
    print("got a notices request")
    notice_records = data.get_notices()
    return jsonify([asdict(row) for row in notice_records])


@app.route("/stats", methods=["GET"])
@request_log
def stats():
    print("got a stats request")
    requests = Requests.get_instance()
    return jsonify(asdict(create_request_stats_response(requests)))


@app.route("/activities", methods=["GET"])
@request_log
def list_activities():
    print("got an activities list request")
    activity_records = data.get_activities()
    return jsonify(
        [
            asdict(create_activity_response(row.name, row.calories_per_60_min))
            for row in activity_records
        ]
    )


@app.route("/activities", methods=["POST"])
@request_log
def add_activity():
    print("got an add activity request")
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return fail("body must be a json object", 400)

    name = body.get("name")
    calories_per_60_min = body.get(CAL_PER_HOUR)
    if name is None or calories_per_60_min is None:
        return fail("name and calories_per_60_min are required", 400)

    if not isinstance(name, str) or name.strip() == "":
        return fail("name must be a non-empty string", 400)

    name = name.strip()

    try:
        calories_per_60_min = float(calories_per_60_min)
    except (TypeError, ValueError):
        return fail("calories_per_60_min must be a number", 400)

    if calories_per_60_min <= 0:
        return fail("calories_per_60_min must be greater than 0", 400)

    if calories_per_60_min == int(calories_per_60_min):
        calories_per_60_min = int(calories_per_60_min)

    incoming = create_activity_request(name, calories_per_60_min)

    activity_records = data.get_activities()

    for row in activity_records:
        if row.name == incoming.name:
            return fail("activity already exists", 400)

    entry = create_activity_record(incoming.name, incoming.calories_per_60_min)
    activity_records.append(entry)

    data.save_activities(activity_records)

    print("saved activity", entry)
    response = create_activity_response(entry.name, entry.calories_per_60_min)
    return jsonify(asdict(response)), 201


@app.route("/calories", methods=["GET"])
@request_log
def calories():
    print("got a calories request", request.args)
    incoming = create_period_request(request.args.get("period"))
    window = business_rules.resolve_period_window(incoming.period)
    if window is None:
        return fail("period must be day, week or month", 400)

    total, matched = business_rules.sum_burned_calories(
        data.get_activities(),
        data.get_logs(),
        window.start,
        window.end,
        announce_unknown=True,
    )

    builder = CaloriesResponseBuilder()
    builder.set_window(incoming.period, window.start, window.end)
    builder.add_totals(total, len(matched))
    builder.add_logs(matched)
    return jsonify(builder.get_result().to_dict())


@app.route("/user", methods=["POST"])
@request_log
def save_user():
    print("got a save user request", request.args)
    age = request.args.get("age")
    gender = request.args.get("gender")
    weight_kg = request.args.get("weight_kg")
    height_cm = request.args.get("height_cm")
    goal = request.args.get("goal")

    if (
        age is None
        or gender is None
        or weight_kg is None
        or height_cm is None
        or goal is None
    ):
        return fail("age, gender, weight_kg, height_cm and goal are required", 400)

    try:
        age = float(age)
        weight_kg = float(weight_kg)
        height_cm = float(height_cm)
    except (TypeError, ValueError):
        return fail("age, weight_kg and height_cm must be numbers", 400)

    if age <= 0 or weight_kg <= 0 or height_cm <= 0:
        return fail("age, weight_kg and height_cm must be greater than 0", 400)

    if age == int(age):
        age = int(age)
    if weight_kg == int(weight_kg):
        weight_kg = int(weight_kg)
    if height_cm == int(height_cm):
        height_cm = int(height_cm)

    incoming = create_user_request(age, gender, weight_kg, height_cm, goal)

    if incoming.gender not in (Gender.MALE, Gender.FEMALE):
        return fail("gender must be male or female", 400)

    if incoming.goal not in ("lose", "maintain", "gain"):
        return fail("goal must be lose, maintain or gain", 400)

    saved = create_user_profile_response(incoming)

    data.save_user(saved)

    print("saved user", saved)
    return jsonify(asdict(saved)), 200


@app.route("/targets", methods=["GET"])
@request_log
def daily_targets():
    print("got a targets request", request.args)
    incoming = create_period_request(request.args.get("period"))
    window = business_rules.resolve_period_window(incoming.period)
    if window is None:
        return fail("period must be day, week or month", 400)

    user = data.get_user()
    if user is None:
        return fail("user is not saved", 400)

    if (
        user.age is None
        or user.gender is None
        or user.weight_kg is None
        or user.height_cm is None
        or user.goal is None
    ):
        return fail("saved user is missing details", 400)

    if user.gender not in (Gender.MALE, Gender.FEMALE):
        return fail("saved user gender is not supported", 400)

    total, _ = business_rules.sum_burned_calories(
        data.get_activities(),
        data.get_logs(),
        window.start,
        window.end,
        announce_unknown=True,
    )
    weekly_calories = business_rules.scale_weekly_calories(window.period, total)
    level = business_rules.choose_lifestyle(weekly_calories, user.gender)

    try:
        result = data.get_targets(user, level)
    except MacrosError as err:
        return fail(str(err), 502)

    response = create_targets_response(
        incoming.period, total, weekly_calories, level, result
    )
    return jsonify(asdict(response))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
