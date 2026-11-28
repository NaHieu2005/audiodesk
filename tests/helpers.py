import json


def send(client, chat, message):
    response = client.post(f"/api/sessions/{chat}/messages", json={"message": message})
    assert response.status_code == 200, response.text
    events = []
    for frame in response.text.strip().split("\n\n"):
        event, data = frame.split("\ndata: ", 1)
        events.append((event.removeprefix("event: "), json.loads(data)))
    return events[-1]


def session(client):
    return client.post("/api/sessions").json()["id"]
