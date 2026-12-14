"""Verifie que les trois API respectent exactement le meme contrat JSON.

Usage : python scripts/check_contract.py spring=http://localhost:8080 express=http://localhost:3000 ...

Pour chaque API on joue la meme sequence de requetes, on normalise les reponses
(nombres en float, id et created_at des lignes creees remplaces par un marqueur
apres verification de leur type) puis on compare toutes les API a la premiere.
Code de sortie 1 au moindre ecart.
"""

import json
import re
import sys
import urllib.error
import urllib.request

ISO_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
PRODUCT_KEYS = ["id", "name", "price", "created_at"]


def call(base, method, path, body=None, raw=None):
    data = None
    headers = {"Accept": "application/json"}
    if raw is not None:
        data = raw.encode("utf-8")
    elif body is not None:
        data = json.dumps(body).encode("utf-8")
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            status, text = resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        status, text = err.code, err.read().decode("utf-8")
    parsed = None
    if text.strip():
        try:
            parsed = json.loads(text)
        except ValueError:
            parsed = {"__non_json__": text[:80]}
    return status, parsed


def numbers_as_float(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, list):
        return [numbers_as_float(v) for v in value]
    if isinstance(value, dict):
        return {k: numbers_as_float(v) for k, v in value.items()}
    return value


def check_product(obj, problems, where):
    """Controle la forme d'un produit : cles, ordre, types."""
    if not isinstance(obj, dict):
        problems.append(f"{where}: produit attendu, recu {type(obj).__name__}")
        return
    if list(obj.keys()) != PRODUCT_KEYS:
        problems.append(f"{where}: cles {list(obj.keys())} au lieu de {PRODUCT_KEYS}")
    if not isinstance(obj.get("id"), int) or isinstance(obj.get("id"), bool):
        problems.append(f"{where}: id n'est pas un entier")
    if not isinstance(obj.get("price"), (int, float)) or isinstance(obj.get("price"), bool):
        problems.append(f"{where}: price n'est pas un nombre JSON ({obj.get('price')!r})")
    if not isinstance(obj.get("created_at"), str) or not ISO_UTC.match(obj.get("created_at", "")):
        problems.append(f"{where}: created_at hors format ISO UTC ({obj.get('created_at')!r})")


def masquer_valeurs_serveur(obj):
    if isinstance(obj, dict) and "id" in obj and "created_at" in obj:
        obj = dict(obj)
        obj["id"] = "<id>"
        obj["created_at"] = "<created_at>"
    return obj


def run_sequence(base, problems, name):
    results = {}
    status, body = call(base, "GET", "/health")
    results["GET /health"] = (status, body)

    status, body = call(base, "GET", "/api/products")
    if isinstance(body, list):
        for i, item in enumerate(body):
            check_product(item, problems, f"{name} GET /api/products[{i}]")
    results["GET /api/products"] = (status, body)

    status, body = call(base, "GET", "/api/products/1")
    check_product(body, problems, f"{name} GET /api/products/1")
    results["GET /api/products/1"] = (status, body)

    results["GET /api/products/999999"] = call(base, "GET", "/api/products/999999")
    results["GET /api/products/abc"] = call(base, "GET", "/api/products/abc")
    results["POST nom vide, prix negatif"] = call(base, "POST", "/api/products", {"name": "  ", "price": -1})
    results["POST corps vide {}"] = call(base, "POST", "/api/products", {})
    results["POST prix en chaine"] = call(base, "POST", "/api/products", {"name": "A", "price": "12"})
    results["POST prix trop grand"] = call(base, "POST", "/api/products", {"name": "A", "price": 100000000})
    results["POST JSON invalide"] = call(base, "POST", "/api/products", raw='{"name":')

    status, created = call(base, "POST", "/api/products", {"name": "Contrat", "price": 12.34})
    check_product(created, problems, f"{name} POST valide")
    results["POST valide"] = (status, masquer_valeurs_serveur(created))
    new_id = created.get("id") if isinstance(created, dict) else None
    if new_id is None:
        problems.append(f"{name}: POST valide sans id, sequence CRUD interrompue")
        return results

    status, body = call(base, "PUT", f"/api/products/{new_id}", {"name": "Contrat modifie", "price": 20.0})
    check_product(body, problems, f"{name} PUT")
    results["PUT valide"] = (status, masquer_valeurs_serveur(body))
    results["PUT invalide"] = call(base, "PUT", f"/api/products/{new_id}", {"name": "", "price": 5})
    status, body = call(base, "GET", f"/api/products/{new_id}")
    results["GET apres PUT"] = (status, masquer_valeurs_serveur(body))
    results["DELETE"] = call(base, "DELETE", f"/api/products/{new_id}")
    results["DELETE deja supprime"] = call(base, "DELETE", f"/api/products/{new_id}")
    results["GET apres DELETE"] = call(base, "GET", f"/api/products/{new_id}")
    results["PUT id inconnu"] = call(base, "PUT", "/api/products/999999", {"name": "X", "price": 1})
    return results


def main(argv):
    targets = []
    for arg in argv:
        name, _, url = arg.partition("=")
        targets.append((name, url.rstrip("/")))
    if len(targets) < 2:
        print(__doc__)
        return 2

    problems = []
    all_results = {name: run_sequence(url, problems, name) for name, url in targets}

    ref_name = targets[0][0]
    ref = all_results[ref_name]
    width = max(len(k) for k in ref)
    print(f"{'requete'.ljust(width)}  " + "  ".join(n.ljust(8) for n, _ in targets) + "  identique")
    for key, (ref_status, ref_body) in ref.items():
        statuses, same = [], True
        for name, _ in targets:
            status, body = all_results[name].get(key, (None, None))
            statuses.append(str(status))
            if status != ref_status or numbers_as_float(body) != numbers_as_float(ref_body):
                same = False
                problems.append(
                    f"{key}: {name} -> {status} {json.dumps(body, ensure_ascii=False)} / "
                    f"{ref_name} -> {ref_status} {json.dumps(ref_body, ensure_ascii=False)}"
                )
        print(f"{key.ljust(width)}  " + "  ".join(s.ljust(8) for s in statuses) + f"  {'oui' if same else 'NON'}")

    if problems:
        print("\nEcarts detectes :")
        for p in problems:
            print(" - " + p)
        return 1
    print(f"\nContrat identique sur {len(targets)} API ({len(ref)} requetes comparees).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
