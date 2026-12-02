"""Tests de non-régression des failles détectées au jour 3 (Bandit, Semgrep)."""
import ast
from pathlib import Path


def test_recherche_injection_sql(client):
    """Bandit B608 / Semgrep tainted-sql-string : la recherche ne doit pas être injectable."""
    client.post("/tasks", json={"title": "Tâche confidentielle"})
    client.post("/tasks", json={"title": "Autre tâche"})
    resp = client.get("/tasks/search", query_string={"q": "' OR '1'='1"})
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_import_yaml_refuse_objet_python(client):
    """Bandit B506 / Semgrep avoid-pyyaml-load : un objet Python dans le YAML doit être refusé."""
    document = "!!python/object/apply:os.system ['echo test-non-regression']"
    resp = client.post("/tasks/import", data=document, content_type="application/x-yaml")
    assert resp.status_code == 400


def test_import_yaml_liste_valide_toujours_acceptee(client):
    """La correction ne doit pas casser l'import normal d'une liste de tâches."""
    document = "- Tâche A\n- Tâche B\n"
    resp = client.post("/tasks/import", data=document, content_type="application/x-yaml")
    assert resp.status_code == 201
    assert resp.get_json() == {"imported": 2}


def _appels_app_run():
    arbre = ast.parse(Path(__file__).resolve().parents[1].joinpath("wsgi.py").read_text())
    return [
        noeud
        for noeud in ast.walk(arbre)
        if isinstance(noeud, ast.Call)
        and isinstance(noeud.func, ast.Attribute)
        and noeud.func.attr == "run"
    ]


def test_serveur_dev_sans_debug():
    """Le serveur de développement ne doit pas être lancé avec debug=True."""
    for appel in _appels_app_run():
        for mot_cle in appel.keywords:
            if mot_cle.arg == "debug":
                assert not (isinstance(mot_cle.value, ast.Constant) and mot_cle.value.value is True)


def test_serveur_dev_pas_toutes_interfaces():
    """Bandit B104 / Semgrep avoid_app_run_with_bad_host : pas d'écoute sur 0.0.0.0."""
    for appel in _appels_app_run():
        for mot_cle in appel.keywords:
            if mot_cle.arg == "host" and isinstance(mot_cle.value, ast.Constant):
                assert mot_cle.value.value != "0.0.0.0"
