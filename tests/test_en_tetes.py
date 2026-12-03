"""Non-régression du DAST : les en-têtes de sécurité doivent être présents sur toutes les routes."""
import pytest

EN_TETES_ATTENDUS = {
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cache-Control": "no-store",
}


@pytest.mark.parametrize(
    "methode, url",
    [
        ("get", "/health"),
        ("get", "/tasks"),
        ("get", "/tasks/search?q=test"),
        ("get", "/tasks/999"),  # réponse d'erreur 404 : les en-têtes doivent y être aussi
        ("post", "/tasks"),  # réponse d'erreur 400 (corps vide)
    ],
)
def test_en_tetes_de_securite(client, methode, url):
    reponse = getattr(client, methode)(url)
    for nom, valeur in EN_TETES_ATTENDUS.items():
        assert reponse.headers.get(nom) == valeur, f"{nom} absent ou incorrect sur {url}"
