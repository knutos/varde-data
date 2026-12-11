"""Henter rutekodene til alle rutene på ut.no og lagrer dem i Ruter.json for Varde.

Rutene i Kartverkets Turrutebasen har et rutenummer, f.eks. «jot89», som er det samme som koden
til ruta på ut.no. Lista kobler koden til ruta på ut.no, så appen kan lenke til rutebeskrivelsen,
f.eks. https://ut.no/rutebeskrivelse/13394577 for «jot89». Bare Pythons standardbibliotek brukes.

Bruk: python3 oppdater_ruter.py [utfil]
"""

import json
import sys
import urllib.request

# Søket på ut.no. API-et bak, api.ut.no, krever innlogging, men nettsidens egen mellomstasjon gjør ikke det.
UT_GRAPHQL = "https://ut.no/api/graphql"
UT_QUERY = """query($paging: CursorPaging) {
  routes(filter: {code: {isNot: null}}, paging: $paging) {
    pageInfo { hasNextPage endCursor }
    edges { node { id code } }
  }
}"""
# Færre ruter enn dette betyr at noe er galt, og da beholdes forrige liste
MINIMUM_ROUTES = 1000


def ut_routes():
    """Alle rutene på ut.no med kode, som (kode, id)."""
    routes, after = [], None
    while True:
        paging = {"first": 200, **({"after": after} if after else {})}
        request = urllib.request.Request(
            UT_GRAPHQL, data=json.dumps({"query": UT_QUERY, "variables": {"paging": paging}}).encode(),
            headers={"content-type": "application/json", "user-agent": "Varde-data (github.com/knutos/varde-data)"})
        page = json.load(urllib.request.urlopen(request, timeout=60))["data"]["routes"]
        for edge in page["edges"]:
            node = edge["node"]
            code = (node.get("code") or "").strip().lower()
            if code:
                routes.append((code, node["id"]))
        if not page["pageInfo"]["hasNextPage"]:
            return routes
        after = page["pageInfo"]["endCursor"]


def main():
    output = sys.argv[1] if len(sys.argv) > 1 else "Ruter.json"
    routes = ut_routes()
    if len(routes) < MINIMUM_ROUTES:
        sys.exit(f"Bare {len(routes)} ruter funnet, forventet minst {MINIMUM_ROUTES}. Beholder forrige liste.")

    # Har flere ruter samme kode, brukes den med lavest id, så lista ikke skifter fra uke til uke
    links = {}
    for code, route_id in sorted(routes, key=lambda route: route[1]):
        links.setdefault(code, route_id)
    with open(output, "w", encoding="utf-8") as file:
        json.dump(dict(sorted(links.items())), file, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(links)} rutekoder lagret i {output}")


if __name__ == "__main__":
    main()
