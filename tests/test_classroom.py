from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from classroom.api import create_app
from classroom.validation import MESHES, ROOT, Invalid, validate

PENDULUM = (ROOT / "model/urdf/pendulum.urdf").read_text()
RPO = (ROOT / "model/urdf/rpo.urdf").read_text()
Q1 = (ROOT / "model/urdf/q1.urdf").read_text()


def test_starters():
    pendulum = ET.fromstring(validate(PENDULUM))
    assert len(pendulum.findall("link")) == 2
    assert pendulum.find("joint").get("type") == "continuous"
    rpo = ET.fromstring(validate(RPO))
    assert len(rpo.findall("link")) == 24
    assert len(rpo.findall("joint")) == 23
    q1 = ET.fromstring(validate(Q1))
    assert len(q1.findall("link")) == 26
    assert len(q1.findall("joint")) == 25
    assert len(q1.findall(".//collision")) == 38
    rpo_meshes = {m.get("filename") for m in rpo.iter("mesh")}
    q1_meshes = {m.get("filename") for m in q1.iter("mesh")}
    assert len(rpo_meshes) == len(q1_meshes) == 24
    assert rpo_meshes.isdisjoint(q1_meshes)
    assert rpo_meshes | q1_meshes == {"../meshes/" + name for name in MESHES}


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "<robot>",
        "<link name='a'/>",
        "<robot name='a'/>",
        '<!DOCTYPE robot [<!ENTITY e "x">]><robot name="&e;"/>',
        RPO.replace("../meshes/base_link.STL", "https://example.org/model.STL"),
        RPO.replace("../meshes/base_link.STL", "../meshes/../../model/LICENSE"),
        RPO.replace('lower="-1"', 'lower="3"', 1),
        PENDULUM.replace("0 1 0", "0 0 0"),
        PENDULUM.replace('radius="0.01"', 'radius="-1"'),
        PENDULUM.replace('length="1.0"', 'length="NaN"'),
        PENDULUM.replace('type="continuous"', 'type="prismatic"'),
        PENDULUM.replace("base_link", "__proto__"),
        PENDULUM.replace("pendulum_link", "base_link"),
        PENDULUM.replace('<parent link="base_link"', '<parent link="absent"'),
        PENDULUM.replace('<parent link="base_link"', '<parent link="pendulum_link"'),
        PENDULUM.replace("</robot>", '<link name="isolated"/></robot>'),
        PENDULUM.replace("<axis", '<axis xyz="0 0 1"/><axis'),
        PENDULUM.replace("<color", '<texture filename="file:///other"/><color'),
        PENDULUM.replace("0.6 0.6 0.6", "2 0 0"),
    ],
)
def test_errors_have_lines(bad):
    with pytest.raises(Invalid) as error:
        validate(bad)
    assert error.value.line >= 1


def test_edits():
    for kind in ("fixed", "prismatic", "revolute", "continuous"):
        result = validate(
            PENDULUM.replace("continuous", kind)
            .replace("<axis", '<limit lower="0" upper="1"/><axis')
            .replace("0 1 0", "  1  0 0 ")
            .replace('radius="0.1"', 'radius="0.2"')
        )
        assert 'xyz="1 0 0"' in result and 'radius="0.2"' in result


def test_session_and_models():
    app = create_app("test")
    first = TestClient(app, base_url="https://testserver")
    second = TestClient(app, base_url="https://testserver")
    for path in (
        "/api/models",
        "/api/models/rpo",
        "/api/models/q1",
        "/meshes/base_link.STL",
        "/meshes/q1_pelvis.STL",
        "/model/LICENSE",
    ):
        assert first.get(path).status_code == 401
    assert first.post("/api/validate", content=PENDULUM).status_code == 401
    assert first.post("/start", json={"password": "wrong"}).status_code == 401
    login = first.post("/start", json={"password": "test"})
    assert (
        "HttpOnly" in login.headers["set-cookie"]
        and "Secure" in login.headers["set-cookie"]
    )
    assert first.get("/session").json() == login.json()
    assert second.get("/session").json() == {"session": None}
    assert first.get("/api/models").json()["q1"] == "PrimeBOT Q1"
    assert first.get("/api/models/rpo").json()["xml"] == RPO
    assert first.get("/api/models/q1").json()["xml"] == Q1
    assert first.get("/api/models/no").status_code == 404
    assert first.get("/meshes/no").status_code == 404
    rpo = first.get("/meshes/base_link.STL")
    assert rpo.content == MESHES["base_link.STL"].read_bytes()
    assert rpo.headers["Link"] == '</model/LICENSE>; rel="license"'
    q1 = first.get("/meshes/q1_pelvis.STL")
    assert q1.content == MESHES["q1_pelvis.STL"].read_bytes()
    assert "Link" not in q1.headers
    assert first.post("/api/validate", content=PENDULUM).status_code == 200
    assert first.post("/api/validate", content=b"x" * 131073).status_code == 413
    assert first.post("/api/validate", content=b"\xff").status_code == 400
    bad = first.post("/api/validate", content=PENDULUM.replace("0 1 0", "0 0 0"))
    assert bad.status_code == 422 and bad.json()["line"] == 29
    first.post("/stop")
    assert first.get("/session").json() == {"session": None}


def test_login_throttle():
    client = TestClient(create_app("test"))
    for _ in range(20):
        assert client.post("/start", json={}).status_code == 401
    assert client.post("/start", json={}).status_code == 429
