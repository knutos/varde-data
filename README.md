# Varde-data

Åpne data som appen Varde henter.

## Hytter.json

Betjente, selvbetjente og ubetjente turisthytter i Norge fra Kartverkets
[N50 Kartdata](https://kartkatalog.geonorge.no/metadata/n50-kartdata/ea192681-d039-42ec-b1bc-f3ce04c189ac),
oppdatert automatisk hver søndag av jobben i `.github/workflows/hytter.yml`.

Hver hytte har navn, posisjon (WGS84), betjeningsgrad (`staffed`, `selfService`, `unstaffed`),
om den eies av DNT, og om den er låst. Hytter som også finnes på [ut.no](https://ut.no), har
lenke til siden sin der i `utno`. Hyttene på ut.no kobles på navn innen 2 km, eller på posisjon
innen 75 meter. Svarer ikke ut.no, brukes lenkene fra forrige uke.

## Ruter.json

Rutekodene til rutene på [ut.no](https://ut.no), som `{"jot89": 13394577}`. Koden er den samme
som rutenummeret i Kartverkets Turrutebasen, så Varde kan lenke fra en sti i kartet til
rutebeskrivelsen, f.eks. `https://ut.no/rutebeskrivelse/13394577`. Lages av `oppdater_ruter.py`
i samme ukentlige jobb.

## Skiloyper.json

DNTs kvistede skiløyper fra Kartverkets
[Turrutebasen](https://kartkatalog.geonorge.no/?text=turrutebasen):
løypene DNT eller et medlemslag har ansvaret for, og som er sesongmerket eller upreparert.
Én strekning per linje, med `linje` som `[breddegrad, lengdegrad]` (WGS84, fem desimaler),
`merking` og `preparering`, og `ruter` med `navn`, `nummer`, `gradering` og `ansvar` for rutene
strekningen hører til. Tekstene er de samme som i Kartverkets kart. Varde viser løypene som
kartlag, viser kortet for en løype og veileder langs den uten nett, og legger skirutene langs
dem. Lages av `oppdater_skiloyper.py` i samme ukentlige jobb.

## Skriptene

Hyttelista lages av `oppdater_hytter.py`, som bare bruker Pythons standardbibliotek:

```
python3 oppdater_hytter.py Hytter.json
```

Data: © Kartverket, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
