"""Henter alle turisthytter fra Kartverkets N50 Kartdata og lagrer dem i Hytter.json for Varde.

N50 finnes bare som én stor nedlasting (en SQL-fil på 25 GB, pakket til 6,7 GB). Hyttene ligger i
tabellen bygning_posisjon, tidlig i fila, så skriptet leser bare starten: det henter den pakkede
fila fortløpende over nettet, pakker ut underveis og stopper når tabellen er lest, etter omtrent
2 GB. Bare Pythons standardbibliotek brukes, så skriptet kan kjøres hvor som helst.

Bruk: python3 oppdater_hytter.py [utfil]
"""

import datetime
import json
import math
import struct
import sys
import urllib.request
import zipfile
import zlib
import io

URL = ("https://nedlasting.geonorge.no/geonorge/Basisdata/N50Kartdata/PostGIS/"
       "Basisdata_0000_Norge_25833_N50Kartdata_PostGIS.zip")
SQL_NAME = "Basisdata_0000_Norge_25833_N50Kartdata_PostGIS.sql"

# Betjeningsgradene som har egne symboler på ut.no. Rastebuer, gapahuker og serveringshytter tas ikke med.
SERVICES = {"Betjent": "staffed", "Selvbetjent": "selfService", "Ubetjent": "unstaffed"}
# Hytteeier 1 er DNT; de andre er Statskog, fjellstyrer og andre eiere
DNT_OWNER = "1"
# Færre hytter enn dette betyr at noe er galt, og da beholdes forrige liste
MINIMUM_CABINS = 800


class RemoteFile(io.RawIOBase):
    """Fila på serveren, lest med Range-forespørsler, så zip-innholdsfortegnelsen kan leses
    uten å laste ned hele fila."""

    def __init__(self, url):
        self.url = url
        self.pos = 0
        head = urllib.request.urlopen(urllib.request.Request(url, method="HEAD"))
        self.size = int(head.headers["Content-Length"])

    def seekable(self):
        return True

    def readable(self):
        return True

    def seek(self, offset, whence=0):
        self.pos = offset if whence == 0 else self.pos + offset if whence == 1 else self.size + offset
        return self.pos

    def tell(self):
        return self.pos

    def readinto(self, buffer):
        count = min(len(buffer), self.size - self.pos)
        if count <= 0:
            return 0
        request = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{self.pos + count - 1}"})
        data = urllib.request.urlopen(request).read()
        buffer[:len(data)] = data
        self.pos += len(data)
        return len(data)


def sql_lines():
    """Linjene i SQL-fila, pakket ut fortløpende fra serveren."""
    archive = zipfile.ZipFile(io.BufferedReader(RemoteFile(URL), buffer_size=1 << 20))
    info = archive.getinfo(SQL_NAME)
    # Dataene starter etter det lokale filhodet: 30 byte, filnavnet og et ekstrafelt
    header = urllib.request.urlopen(urllib.request.Request(
        URL, headers={"Range": f"bytes={info.header_offset}-{info.header_offset + 29}"})).read()
    name_length, extra_length = struct.unpack("<HH", header[26:30])
    start = info.header_offset + 30 + name_length + extra_length
    response = urllib.request.urlopen(urllib.request.Request(URL, headers={"Range": f"bytes={start}-"}))
    inflater = zlib.decompressobj(-15)
    rest = b""
    while True:
        chunk = response.read(1 << 20)
        if not chunk:
            break
        lines = (rest + inflater.decompress(chunk)).split(b"\n")
        rest = lines.pop()
        for line in lines:
            yield line.decode("utf-8", "ignore")


def building_rows():
    """Radene i tabellen bygning_posisjon, som kolonnenavn → verdi."""
    columns = None
    for line in sql_lines():
        if line.startswith("COPY ") and ".bygning_posisjon " in line:
            columns = [name.strip() for name in line[line.index("(") + 1:line.index(")")].split(",")]
        elif columns is not None:
            if line == "\\.":
                return
            yield dict(zip(columns, line.split("\t")))


def point(hex_wkb):
    """Koordinatene i et punkt lagret som (E)WKB i heksadesimal."""
    data = bytes.fromhex(hex_wkb)
    order = "<" if data[0] == 1 else ">"
    geometry_type = struct.unpack(order + "I", data[1:5])[0]
    offset = 9 if geometry_type & 0x20000000 else 5
    return struct.unpack(order + "dd", data[offset:offset + 16])


def utm33_to_latlon(easting, northing):
    """Fra EUREF89 UTM sone 33 (EPSG:25833) til breddegrad og lengdegrad."""
    a = 6378137.0
    f = 1 / 298.257222101
    k0 = 0.9996
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    x = easting - 500000.0
    mu = northing / k0 / (a * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    phi1 = (mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu)
            + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu)
            + (151 * e1 ** 3 / 96) * math.sin(6 * mu) + (1097 * e1 ** 4 / 512) * math.sin(8 * mu))
    n1 = a / math.sqrt(1 - e2 * math.sin(phi1) ** 2)
    t1 = math.tan(phi1) ** 2
    c1 = ep2 * math.cos(phi1) ** 2
    r1 = a * (1 - e2) / (1 - e2 * math.sin(phi1) ** 2) ** 1.5
    d = x / (n1 * k0)
    lat = phi1 - (n1 * math.tan(phi1) / r1) * (
        d ** 2 / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1 ** 2 - 9 * ep2) * d ** 4 / 24
        + (61 + 90 * t1 + 298 * c1 + 45 * t1 ** 2 - 252 * ep2 - 3 * c1 ** 2) * d ** 6 / 720)
    lon = (d - (1 + 2 * t1 + c1) * d ** 3 / 6
           + (5 - 2 * c1 + 28 * t1 - 3 * c1 ** 2 + 8 * ep2 + 24 * t1 ** 2) * d ** 5 / 120) / math.cos(phi1)
    return math.degrees(lat), 15 + math.degrees(lon)


def main():
    output = sys.argv[1] if len(sys.argv) > 1 else "Hytter.json"
    cabins = []
    for row in building_rows():
        # 956 er turisthytte
        if row.get("bygningstype") != "956" or row.get("betjeningsgrad") not in SERVICES:
            continue
        name = (row.get("navn") or "").strip()
        if not name or name == "\\N":
            continue
        latitude, longitude = utm33_to_latlon(*point(row["posisjon"]))
        is_dnt = row.get("hytteeier") == DNT_OWNER
        locked = row.get("tilgjengelighet") == "Låst"
        cabins.append({
            "id": f"n50/{row['objid']}",
            "name": name,
            "latitude": round(latitude, 6),
            "longitude": round(longitude, 6),
            "service": SERVICES[row["betjeningsgrad"]],
            "isDNT": is_dnt,
            "isLocked": locked,
            "hasDNTLock": is_dnt and locked,
        })

    if len(cabins) < MINIMUM_CABINS:
        sys.exit(f"Bare {len(cabins)} hytter funnet, forventet minst {MINIMUM_CABINS}. Beholder forrige liste.")

    cabins.sort(key=lambda cabin: (cabin["name"], cabin["id"]))
    with open(output, "w", encoding="utf-8") as file:
        json.dump(cabins, file, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(cabins)} hytter lagret i {output} ({datetime.date.today()})")


if __name__ == "__main__":
    main()
