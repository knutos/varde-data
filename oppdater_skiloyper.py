"""Henter DNTs kvistede skiløyper fra Kartverkets Turrutebasen og lagrer dem i Skiloyper.json for Varde.

Løypene er de DNT eller et medlemslag har ansvaret for, og som er sesongmerket (merking SM)
eller upreparert (preparering U), samme utvalg som appen viser og styrer skirutene etter.
Lagres som en liste med linjer, hver linje en liste med [breddegrad, lengdegrad] i WGS84,
med fem desimaler (omtrent én meter). Bare Pythons standardbibliotek brukes.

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
GML = "{http://www.opengis.net/gml/3.2}"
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


def main():
    output = sys.argv[1] if len(sys.argv) > 1 else "Skiloyper.json"
    root = ElementTree.fromstring(fetch())
    lines = []
    for pos_list in root.iter(f"{GML}posList"):
        values = [float(value) for value in pos_list.text.split()]
        line = [[round(values[i], 5), round(values[i + 1], 5)] for i in range(0, len(values) - 1, 2)]
        if len(line) > 1:
            lines.append(line)
    if len(lines) < MINIMUM_LINES:
        sys.exit(f"Bare {len(lines)} løyper funnet, forventet minst {MINIMUM_LINES}. Beholder forrige fil.")

    # Samme rekkefølge hver uke, så fila bare endres når løypene gjør det
    lines.sort()
    # Én løype per linje, så fila kan leses i Xcode og endringene fra uke til uke ses i git
    with open(output, "w", encoding="utf-8") as file:
        file.write("[\n" + ",\n".join(json.dumps(line, separators=(",", ":")) for line in lines) + "\n]\n")
    print(f"{len(lines)} kvistede løyper lagret i {output}")


if __name__ == "__main__":
    main()
