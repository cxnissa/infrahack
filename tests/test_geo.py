from estado import geo


def test_distancia_cero_y_simetrica():
    assert geo.distancia_m(-33.06, -71.57, -33.06, -71.57) == 0
    a = geo.distancia_m(-33.06, -71.57, -33.07, -71.58)
    b = geo.distancia_m(-33.07, -71.58, -33.06, -71.57)
    assert abs(a - b) < 1e-6


def test_un_grado_de_latitud_son_unos_111_km():
    assert 111_000 < geo.distancia_m(0, 0, 1, 0) < 111_400


def test_distancias_de_los_lugares_de_prueba(lugares):
    def d(a, b):
        return geo.distancia_m(*geo.coords(a, lugares), *geo.coords(b, lugares))

    assert 330 < d("pasaje_5", "villa_alto_aromos") < 370
    assert d("quebrada_peumo", "villa_alto_aromos") > 500
    assert d("grifo_2", "acacias_p3") < 80
    assert d("grifo_1", "acacias_p3") > 300 and d("grifo_3", "acacias_p3") > 300


def test_coords_busca_en_lugares_grifos_y_zonas(lugares):
    assert geo.coords("aromos_p5", lugares) is not None
    assert geo.coords("grifo_1", lugares) is not None
    assert geo.coords("villa_alto_aromos", lugares) is not None


def test_coords_desconocido_o_vacio(lugares):
    assert geo.coords("no_existe", lugares) is None
    assert geo.coords(None, lugares) is None
    assert geo.coords("x", {"lugares": [{"id": "x", "lat": None, "lon": None}]}) is None
