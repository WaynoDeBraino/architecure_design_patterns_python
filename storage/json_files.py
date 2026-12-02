import json


def read_json(path):
    file = open(path, "r")
    data = json.loads(file.read())
    file.close()
    return data


def write_json(path, data):
    file = open(path, "w")
    file.write(json.dumps(data, indent=2))
    file.close()
