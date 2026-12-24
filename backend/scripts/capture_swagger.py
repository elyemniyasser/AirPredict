"""
capture_swagger.py — Captures d'écran Swagger pour le rapport et les slides (Personne B)

Prérequis : l'API tourne sur http://localhost:8000 (Docker ou uvicorn)
            pip install playwright   (utilise le navigateur Edge déjà installé)
Lancer depuis le dossier AirPredict/ :  python backend/scripts/capture_swagger.py
Les images sont enregistrées dans captures/.
"""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "captures"
DEMO = ROOT / "demo_secours"
API = "http://localhost:8000"
OUT.mkdir(exist_ok=True)


def op_block(page, method, path):
    """Le bloc Swagger d'un endpoint, ex. ('post', '/predict')."""
    return page.locator(f".opblock-{method}").filter(
        has=page.locator(".opblock-summary-path", has_text=path)).first


def run(page, method, path, filename, body=None, query=None):
    block = op_block(page, method, path)
    block.locator(".opblock-summary").first.click()
    block.get_by_role("button", name="Execute").or_(
        block.get_by_role("button", name="Try it out")).first.wait_for()
    try_it = block.get_by_role("button", name="Try it out")
    if try_it.count():                       # déjà actif si l'endpoint a été utilisé avant
        try_it.click()
    if query:
        for name, value in query.items():
            block.locator(f"input[placeholder='{name}']").fill(str(value))
    if body is not None:
        block.locator("textarea.body-param__text").fill(json.dumps(body, indent=1, ensure_ascii=False))
    with page.expect_response(lambda r: path in r.url):   # attendre la VRAIE réponse
        block.get_by_role("button", name="Execute").click()
    block.locator(".live-responses-table").wait_for()
    page.wait_for_timeout(700)
    block.screenshot(path=str(OUT / filename))
    block.locator(".opblock-summary").first.click()   # replier le bloc
    print("ok", filename)


def main():
    request_ok = json.loads((DEMO / "predict_request.json").read_text(encoding="utf-8"))
    request_bad = json.loads((DEMO / "predict_request_invalide.json").read_text(encoding="utf-8"))
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1300, "height": 900}, device_scale_factor=1.5)
        page.goto(f"{API}/docs")
        page.locator(".opblock").first.wait_for()
        page.wait_for_timeout(800)
        page.screenshot(path=str(OUT / "01_swagger_vue_ensemble.png"), full_page=True)
        print("ok 01_swagger_vue_ensemble.png")

        run(page, "get", "/health", "02_health.png")
        run(page, "get", "/sample-input", "03_sample_input.png")
        run(page, "post", "/predict", "04_predict_ok.png", body=request_ok)
        run(page, "post", "/predict", "05_predict_erreur_422.png", body=request_bad)
        run(page, "get", "/metrics", "06_metrics.png")
        run(page, "get", "/model-info", "07_model_info.png")
        browser.close()


if __name__ == "__main__":
    main()
