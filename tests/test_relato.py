from datetime import date

from monitor.relato import comparativa, fecha_humana, relato_campana
from monitor.schemas import Etiqueta, Fenologia, Pico


def pico(fecha: date, ndvi: float, etiqueta: Etiqueta) -> Pico:
    return Pico(fecha=fecha, ndvi=ndvi, prominencia=0.3, etiqueta=etiqueta, observaciones=5)


def test_fecha_humana_decenas():
    assert fecha_humana(date(2022, 10, 5)) == "principios de octubre"
    assert fecha_humana(date(2022, 10, 15)) == "mediados de octubre"
    assert fecha_humana(date(2022, 10, 28)) == "fines de octubre"


def test_relato_sin_picos():
    r = relato_campana(Fenologia(picos=[], doble_cultivo=False))
    assert r == "No se detectó un ciclo de cultivo claro en esta campaña."


def test_relato_un_pico():
    feno = Fenologia(picos=[pico(date(2023, 1, 15), 0.7, "cultivo-primera")], doble_cultivo=False)
    r = relato_campana(feno)
    assert r == "Hubo un cultivo (cultivo de primera), con su mejor momento a mediados de enero."


def test_relato_doble_cultivo():
    feno = Fenologia(
        picos=[
            pico(date(2022, 10, 28), 0.72, "cereal-invierno"),
            pico(date(2023, 3, 8), 0.68, "cultivo-segunda"),
        ],
        doble_cultivo=True,
    )
    r = relato_campana(feno)
    assert "dos cultivos" in r
    assert "fines de octubre" in r
    assert "principios de marzo" in r
    # honestidad del método: especies siempre como "probable"
    assert "probable trigo" in r
    assert "probable soja" in r


def test_relato_dos_picos_sin_doble_cultivo_menciona_el_menor():
    feno = Fenologia(
        picos=[
            pico(date(2022, 10, 10), 0.5, "cereal-invierno"),
            pico(date(2023, 1, 20), 0.7, "cultivo-primera"),
        ],
        doble_cultivo=False,
    )
    r = relato_campana(feno)
    assert r.startswith("Hubo un cultivo (cultivo de primera)")
    assert "otro pico menor a principios de octubre" in r


def test_comparativa_mas_tarde_y_mas_abajo():
    actual = Fenologia(picos=[pico(date(2024, 2, 4), 0.6, "cultivo-primera")], doble_cultivo=False)
    anterior = Fenologia(
        picos=[pico(date(2023, 1, 15), 0.75, "cultivo-primera")], doble_cultivo=False
    )
    r = comparativa(actual, "2023/24", anterior, "2022/23")
    assert r == "El mejor momento llegó 20 días más tarde que en 2022/23, un 20% más abajo."


def test_comparativa_parecida():
    actual = Fenologia(
        picos=[pico(date(2024, 1, 17), 0.74, "cultivo-primera")], doble_cultivo=False
    )
    anterior = Fenologia(
        picos=[pico(date(2023, 1, 15), 0.75, "cultivo-primera")], doble_cultivo=False
    )
    r = comparativa(actual, "2023/24", anterior, "2022/23")
    assert (
        r == "El mejor momento llegó en fechas parecidas a 2022/23, a un nivel de verdor parecido."
    )


def test_comparativa_sin_picos_es_none():
    seca = Fenologia(picos=[], doble_cultivo=False)
    con = Fenologia(picos=[pico(date(2023, 1, 15), 0.7, "cultivo-primera")], doble_cultivo=False)
    assert comparativa(con, "2023/24", seca, "2022/23") is None
    assert comparativa(seca, "2023/24", con, "2022/23") is None
