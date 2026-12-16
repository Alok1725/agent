from contextlib import asynccontextmanager

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.agent import build_agent
from app.api.main import Services, create_app
from app.api.sessions import SessionSigner
from app.employees.access import Identity
from app.employees.login import LoginError
from tests.fakes import FailingFakeModel, RecordingFakeModel

PEOPLE = {"E101": Identity("E101", "hr"), "E102": Identity("E102", "employee")}
SIGNER = SessionSigner("test secret")


def fake_login(employee_id):
    employee_id = employee_id.strip().upper()
    if employee_id not in PEOPLE:
        raise LoginError(f"No employee {employee_id}")
    return PEOPLE[employee_id]


def make_client(model, transcribe=None, speak=None):
    checkpointer = InMemorySaver()  # shared by all requests, like the real server's

    @asynccontextmanager
    async def open_agent(who):
        yield build_agent(model, checkpointer, user=who)

    services = Services(fake_login, open_agent, transcribe, speak, SIGNER)
    return TestClient(create_app(services))


def answers(*texts):
    return RecordingFakeModel(messages=iter([AIMessage(text) for text in texts]))


def log_in(client, employee_id):
    token = client.post("/api/login", json={"employee_id": employee_id}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_check():
    response = make_client(answers()).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_login_gives_a_token_and_the_role_comes_from_the_records():
    response = make_client(answers()).post("/api/login", json={"employee_id": " e101 "})

    assert response.status_code == 200
    body = response.json()
    assert (body["employee_id"], body["role"]) == ("E101", "hr")
    assert SIGNER.read(body["token"]).employee_id == "E101"


def test_unknown_and_malformed_ids_get_the_same_refusal():
    client = make_client(answers())

    unknown = client.post("/api/login", json={"employee_id": "E199"})
    malformed = client.post("/api/login", json={"employee_id": "admin"})

    assert unknown.status_code == malformed.status_code == 401
    assert unknown.json() == malformed.json()


def test_chat_without_a_valid_token_is_refused():
    client = make_client(answers("hello"))

    assert client.post("/api/chat", json={"message": "hi"}).status_code == 401
    bad = {"Authorization": "Bearer not-a-token"}
    assert client.post("/api/chat", json={"message": "hi"}, headers=bad).status_code == 401


def test_a_token_for_someone_no_longer_in_the_records_is_refused():
    client = make_client(answers("hello"))
    gone = {"Authorization": f"Bearer {SIGNER.issue('E199')}"}

    assert client.post("/api/chat", json={"message": "hi"}, headers=gone).status_code == 401


def test_chat_answers_and_remembers_the_conversation():
    model = answers("You get 12 sick days.", "Yes, per calendar year.")
    client = make_client(model)
    me = log_in(client, "E102")

    first = client.post("/api/chat", json={"message": "How many sick days?"}, headers=me)
    client.post("/api/chat", json={"message": "Per year?"}, headers=me)

    assert first.status_code == 200
    assert first.json() == {"answer": "You get 12 sick days."}
    second_call = " ".join(str(m.content) for m in model.seen[1])
    assert "How many sick days?" in second_call


def test_one_users_conversation_is_never_shown_to_another():
    model = answers("noted", "hello")
    client = make_client(model)

    client.post("/api/chat", json={"message": "My secret is pineapple"}, headers=log_in(client, "E102"))
    client.post("/api/chat", json={"message": "hi"}, headers=log_in(client, "E101"))

    hr_call = " ".join(str(m.content) for m in model.seen[1])
    assert "pineapple" not in hr_call


def test_a_model_outage_gives_a_clear_error_not_a_crash():
    client = make_client(FailingFakeModel(messages=iter([])))
    me = log_in(client, "E102")

    response = client.post("/api/chat", json={"message": "How many sick days?"}, headers=me)

    assert response.status_code == 503
    assert "try again" in response.json()["detail"].lower()
