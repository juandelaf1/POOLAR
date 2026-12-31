# H-01: aislamiento entre personas individuales en listado y exports.
# Datos sintéticos obligatorios (synthetic_pilot); sin datos reales.
from fastapi.testclient import TestClient


def _registrar_y_autenticar(client: TestClient, nombre: str, email: str):
    r = client.post(
        "/personas/registro",
        json={"nombre": nombre, "email": email, "password": "secret123"},
    )
    assert r.status_code == 201, r.text
    persona_id = r.json()["id"]
    r2 = client.post("/auth/token", json={"email": email, "password": "secret123"})
    assert r2.status_code == 200, r2.text
    headers = {"Authorization": f"Bearer {r2.json()['access_token']}"}
    return persona_id, headers


def _crear_necesidad(client, headers, persona_id, titulo, visibilidad="privada"):
    r = client.post(
        "/necesidades",
        params={
            "titulo": titulo,
            "descripcion": "Necesidad sintética de aislamiento H-01",
            "persona_id": persona_id,
            "visibilidad": visibilidad,
        },
        headers=headers,
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_h01_b_no_ve_ni_exporta_necesidad_privada_de_a(client: TestClient):
    persona_a, headers_a = _registrar_y_autenticar(
        client, "Persona A H01", "h01a@test.local"
    )
    _, headers_b = _registrar_y_autenticar(client, "Persona B H01", "h01b@test.local")

    creada = _crear_necesidad(client, headers_a, persona_a, "Privada de A")
    need_id = creada["id"]
    # La propietaria sí ve su persona_id en su propia necesidad.
    assert creada["persona_id"] == persona_a

    # Listado: B no ve la privada de A; A sí.
    listado_b = client.get("/necesidades", headers=headers_b)
    assert listado_b.status_code == 200
    assert need_id not in [n["id"] for n in listado_b.json()]

    listado_a = client.get("/necesidades", headers=headers_a)
    assert listado_a.status_code == 200
    propias_a = [n for n in listado_a.json() if n["id"] == need_id]
    assert len(propias_a) == 1
    assert propias_a[0]["persona_id"] == persona_a

    # Export JSON: solo propias.
    export_b = client.get("/exportar/necesidades", headers=headers_b)
    assert export_b.status_code == 200
    assert need_id not in [n["id"] for n in export_b.json()["export"]]

    export_a = client.get("/exportar/necesidades", headers=headers_a)
    assert need_id in [n["id"] for n in export_a.json()["export"]]

    # Export CSV: solo propias.
    csv_b = client.get("/exportar/csv", headers=headers_b)
    assert csv_b.status_code == 200
    assert "Privada de A" not in csv_b.json()["export"]

    csv_a = client.get("/exportar/csv", headers=headers_a)
    assert "Privada de A" in csv_a.json()["export"]


def test_h01_b_ve_compartible_de_a_sin_su_persona_id(client: TestClient):
    persona_a, headers_a = _registrar_y_autenticar(
        client, "Persona A H01C", "h01ac@test.local"
    )
    _, headers_b = _registrar_y_autenticar(client, "Persona B H01C", "h01bc@test.local")

    creada = _crear_necesidad(
        client, headers_a, persona_a, "Compartible de A", visibilidad="compartible"
    )

    listado_b = client.get("/necesidades", headers=headers_b)
    assert listado_b.status_code == 200
    visibles = [n for n in listado_b.json() if n["id"] == creada["id"]]
    assert len(visibles) == 1
    # Descubrimiento sí, identidad protegida.
    assert visibles[0]["persona_id"] is None

    # Pero el export de B sigue siendo solo de B.
    export_b = client.get("/exportar/necesidades", headers=headers_b)
    assert creada["id"] not in [n["id"] for n in export_b.json()["export"]]
