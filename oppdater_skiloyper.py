"""Henter DNTs kvistede skiløyper fra Kartverkets Turrutebasen og lagrer dem i Skiloyper.json for Varde.

Løypene er de DNT eller et medlemslag har ansvaret for, og som er sesongmerket (merking SM)
eller upreparert (preparering U), samme utvalg som appen viser og styrer skirutene etter.

Fila er en liste med strekninger, én per linje. Hver strekning har linjen som
[breddegrad, lengdegrad] i WGS84 med fem desimaler (omtrent én meter), merkingen og
prepareringen, og rutene den hører til, med navn, rutenummer, gradering og hvem som har
ansvaret. Tekstene er de samme som i Kartverkets kart, så Varde kan vise kortet for en løype
uten nett. Bare Pythons standardbibliotek brukes.

Bruk: python3 oppdater_skiloyper.py [utfil]
"""

import json
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ElementTree

WFS = "https://wfs.geonorge.no/skwms1/wfs.turogfriluftsruter"
NAMESPACES = ('xmlns:fes="http://www.opengis.net/fes/2.0" xmlns:gml="http://www.opengis.net/gml/3.2" '
              'xmlns:app="http://skjema.geonorge.no/SOSI/produktspesifikasjon/TurOgFriluftsruter/20171210"')
FILTER = (f"<fes:Filter {NAMESPACES}><fes:And>"
          '<fes:PropertyIsLike wildCard="*" singleChar="." escapeChar="!">'
          "<fes:ValueReference>app:skiløypeInfo/app:SkiløypeInfo/app:vedlikeholdsansvarlig</fes:ValueReference>"
          "<fes:Literal>DNT*</fes:Literal></fes:PropertyIsLike>"
          "<fes:Or>"
          "<fes:PropertyIsEqualTo><fes:ValueReference>app:merking</fes:ValueReference>"
          "<fes:Literal>SM</fes:Literal></fes:PropertyIsEqualTo>"
          "<fes:PropertyIsEqualTo><fes:ValueReference>app:preparering</fes:ValueReference>"
          "<fes:Literal>U</fes:Literal></fes:PropertyIsEqualTo>"
          "</fes:Or></fes:And></fes:Filter>")
APP = "{http://skjema.geonorge.no/SOSI/produktspesifikasjon/TurOgFriluftsruter/20171210}"
GML = "{http://www.opengis.net/gml/3.2}"
# Kodene i WFS-tjenesten, med tekstene Kartverkets kart (WMS) viser for dem
MARKING = {"SM": "Sesongmerket", "JA": "Merket", "NEI": "Ikke merket"}
PREPARATION = {"U": "Upreparert eller lite preparert løype", "PM": "Maskinpreparert"}
GRADING = {"G": "Enkel", "B": "Middels", "R": "Krevende", "S": "Ekspert", "I": "Ikke gradert"}
# Færre løyper enn dette betyr at noe er galt, og da beholdes forrige fil
MINIMUM_LINES = 200


def fetch():
    """Svaret fra Kartverket. Tjenesten svarer av og til ikke, så det prøves tre ganger."""
    query = urllib.parse.urlencode({
        "service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": "app:Skiløype",
        "srsName": "urn:ogc:def:crs:EPSG::4326", "filter": FILTER, "count": "20000",
    })
    request = urllib.request.Request(f"{WFS}?{query}",
                                     headers={"user-agent": "Varde-data (github.com/knutos/varde-data)"})
    for attempt in range(3):
        try:
            return urllib.request.urlopen(request, timeout=180).read()
        except Exception as error:
            if attempt == 2:
                raise
            print(f"Forsøk {attempt + 1} feilet: {error}")
            time.sleep(30)


def text(element, name):
    """Teksten i et felt, eller None når feltet mangler eller er tomt."""
    value = element.findtext(f"{APP}{name}")
    value = value.strip() if value else ""
    return value or None


def segment(feature):
    """Én strekning, eller None uten linje."""
    pos_list = feature.find(f".//{GML}posList")
    if pos_list is None or not pos_list.text:
        return None
    values = [float(value) for value in pos_list.text.split()]
    line = [[round(values[i], 5), round(values[i + 1], 5)] for i in range(0, len(values) - 1, 2)]
    if len(line) < 2:
        return None
    routes = []
    for info in feature.iter(f"{APP}SkiløypeInfo"):
        maintainer = text(info, "vedlikeholdsansvarlig")
        # Bare rutene DNT eller et medlemslag har ansvaret for, som i appen
        if not maintainer or not maintainer.startswith("DNT"):
            continue
        name = text(info, "rutenavn")
        grading = text(info, "gradering")
        route = {
            "navn": None if not name or name.lower() == "ukjent" else name,
            "nummer": text(info, "rutenummer"),
            "gradering": GRADING.get(grading, grading) if grading else None,
            "ansvar": maintainer,
        }
        if route not in routes:
            routes.append(route)
    marking, preparation = text(feature, "merking"), text(feature, "preparering")
    return {
        "merking": MARKING.get(marking, marking) if marking else None,
        "preparering": PREPARATION.get(preparation, preparation) if preparation else None,
        "ruter": routes,
        "linje": line,
    }


def main():
    output = sys.argv[1] if len(sys.argv) > 1 else "Skiloyper.json"
    root = ElementTree.fromstring(fetch())
    segments = [found for found in map(segment, root.iter(f"{APP}Skiløype")) if found]
    if len(segments) < MINIMUM_LINES:
        sys.exit(f"Bare {len(segments)} løyper funnet, forventet minst {MINIMUM_LINES}. Beholder forrige fil.")

    # Samme rekkefølge hver uke, så fila bare endres når løypene gjør det.
    # Én strekning per linje, så fila kan leses i Xcode og endringene ses i git.
    segments.sort(key=lambda found: found["linje"])
    with open(output, "w", encoding="utf-8") as file:
        file.write("[\n" + ",\n".join(json.dumps(found, ensure_ascii=False, separators=(",", ":"))
                                      for found in segments) + "\n]\n")
    print(f"{len(segments)} kvistede løyper lagret i {output}")


if __name__ == "__main__":
    main()
