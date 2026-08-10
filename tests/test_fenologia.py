import random

from monitor.fenologia import analyze_campaign, campaign_start_year


def test_campaign_start_year():
    assert campaign_start_year("2022/23") == 2022


def test_double_crop_detected(serie_doble_cultivo):
    fechas, ndvi = serie_doble_cultivo
    r = analyze_campaign(fechas, ndvi, "2022/23")
    assert r.doble_cultivo is True
    etiquetas = {p.etiqueta for p in r.picos}
    assert "cereal-invierno" in etiquetas
    assert "cultivo-segunda" in etiquetas


def test_single_peak_is_not_double_crop(serie_un_pico):
    fechas, ndvi = serie_un_pico
    r = analyze_campaign(fechas, ndvi, "2022/23")
    assert r.doble_cultivo is False
    assert len(r.picos) == 1
    assert r.picos[0].etiqueta == "cultivo-primera"


def test_drought_has_no_peaks(serie_sequia):
    fechas, ndvi = serie_sequia
    r = analyze_campaign(fechas, ndvi, "2022/23")
    assert r.picos == []
    assert r.doble_cultivo is False


def test_gaps_do_not_break_detection(serie_doble_cultivo):
    fechas, ndvi = serie_doble_cultivo
    # drop a 40-day window to simulate clouds
    keep = [(f, v) for f, v in zip(fechas, ndvi) if not (f.month == 9 and f.day < 25)]
    fechas2, ndvi2 = [f for f, _ in keep], [v for _, v in keep]
    r = analyze_campaign(fechas2, ndvi2, "2022/23")
    assert r.doble_cultivo is True


def test_shuffled_points_still_detected(serie_doble_cultivo):
    """A client (e.g. POST /fenologia) may send points out of date order;
    analyze_campaign must sort before interpolating, not trust the caller."""
    fechas, ndvi = serie_doble_cultivo
    paired = list(zip(fechas, ndvi))
    random.Random(42).shuffle(paired)
    fechas_shuffled = [f for f, _ in paired]
    ndvi_shuffled = [v for _, v in paired]
    original_fechas = list(fechas_shuffled)
    original_ndvi = list(ndvi_shuffled)

    r = analyze_campaign(fechas_shuffled, ndvi_shuffled, "2022/23")

    assert r.doble_cultivo is True
    assert len(r.picos) == 2
    # inputs must not be mutated (fenologia.py stays pure)
    assert fechas_shuffled == original_fechas
    assert ndvi_shuffled == original_ndvi
