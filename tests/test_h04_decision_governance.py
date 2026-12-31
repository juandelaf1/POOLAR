# H-04: ambas rutas de decisión deben seguir la misma política (HITL).
# Ruta real, sin monkeypatch del evaluador en las llamadas de decisión.
import pytest

from src.core.ports import automation_evaluator


def test_h04_evaluador_ambas_acciones_de_decision_son_human_review():
    contexto_admin = {
        "actor_type": "organizacion",
        "actor_rol": "administrador",
        "is_destinatario": False,
    }
    for accion in ("create_decision", "create_decision_for_initiative"):
        resultado = automation_evaluator.evaluate(
            {"action": accion, "origen_datos": "synthetic_pilot"}, contexto_admin
        )
        assert resultado["route"] == "human_review", (accion, resultado)
        assert resultado["requires_human_review"] is True


def test_h04_ruta_real_ambos_endpoints_quedan_en_revision(client, headers_a, org_a):
    org_id = org_a["org_id"]
    r = client.post(
        "/necesidades",
        params={"titulo": "N H04", "descripcion": "desc h04 ok", "visibilidad": "privada"},
        headers=headers_a,
    )
    assert r.status_code == 201, r.text
    nid = r.json()["id"]

    r = client.post(
        "/problemas-colectivos",
        json={
            "descripcion": "Problema H04 suficientemente descriptivo",
            "necesidades_asociadas": [nid],
            "origen_datos": "synthetic_pilot",
            "personas_participantes": [],
            "organizaciones_participantes": [],
        },
        headers=headers_a,
    )
    assert r.status_code == 201, r.text
    pj = r.json()
    if pj.get("status") == "pending_review":
        pytest.skip("El setup quedó en revisión humana; no es el objeto de H-04")
    pid = pj.get("id") or pj.get("problema_id")

    r = client.post(
        "/iniciativas",
        params={
            "necesidad_id": nid,
            "responsable_id": org_id,
            "criterios_decision": "criterio h04 suficiente",
            "problema_colectivo_id": pid,
        },
        headers=headers_a,
    )
    assert r.status_code == 201, r.text
    ij = r.json()
    if ij.get("status") == "pending_review":
        pytest.skip("El setup quedó en revisión humana; no es el objeto de H-04")
    iid = ij.get("id") or ij.get("iniciativa_id")
    assert iid

    # POST /decisiones (sin parchear el evaluador).
    r1 = client.post(
        "/decisiones",
        params={
            "iniciativa_id": iid,
            "tipo_decision": "aprobacion",
            "alternativa_elegida": "A",
            "motivo": "motivo h04 suficiente",
            "responsable_decision": org_id,
            "version_metodologia": "v1",
        },
        headers=headers_a,
    )
    assert r1.status_code in (200, 201), r1.text
    assert r1.json().get("status") == "pending_review", r1.json()

    # POST /iniciativas/{id}/decisiones: misma ruta que la anterior.
    r2 = client.post(
        f"/iniciativas/{iid}/decisiones",
        params={
            "tipo_decision": "aprobacion",
            "alternativa_elegida": "A",
            "motivo": "motivo h04 suficiente",
            "version_metodologia": "v1",
        },
        headers=headers_a,
    )
    assert r2.status_code in (200, 201), r2.text
    assert r2.json().get("status") == "pending_review", r2.json()
    assert r2.json().get("governance_route") == "human_review"
