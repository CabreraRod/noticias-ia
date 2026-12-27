"""Tests del generador. Correr con:  python -m unittest discover -s tests"""

import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import generar as g  # noqa: E402

AHORA = datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc)


def articulo(medio, peso, titulo="OpenAI lanza un modelo", horas=2):
    return g.Articulo(titulo=titulo, link=f"https://{medio}.com/x", medio=medio, peso_medio=peso,
                      fecha=AHORA - timedelta(hours=horas), extracto="", via_agregador=False, idioma="en")


def candidata(id_, titulo, link=None, parecida=None):
    return {"id": id_, "componentes": {"cobertura": 0.5, "fuente": 0.9, "recencia": 0.9},
            "titulo_original": titulo, "extracto": "", "medio": "Reuters", "link": link or f"https://r.com/{id_}",
            "medios": ["Reuters", "AP"], "fecha": AHORA.isoformat(), "parecida_a": parecida}


def evaluacion(id_, importancia=7, **kw):
    datos = dict(id=id_, importancia=importancia, es_ia=True, duplicado_de=None,
                 titulo=f"Título {id_}", resumen="Resumen.", descripcion="Descripción.")
    datos.update(kw)
    return g.Evaluacion(**datos)


class TestScore(unittest.TestCase):
    def test_pesos_suman_uno(self):
        self.assertAlmostEqual(sum(g.PESOS.values()), 1.0)

    def test_cobertura_ponderada_por_reputacion(self):
        locales = g.Historia([articulo(f"tv{i}", g.PESO_DESCONOCIDO) for i in range(4)])
        grandes = g.Historia([articulo(m, 1.0) for m in ("reuters", "bloomberg", "nyt", "ft")])
        self.assertGreater(g.componentes(grandes, AHORA)["cobertura"], g.componentes(locales, AHORA)["cobertura"])

    def test_cobertura_tope_y_medio_repetido(self):
        muchos = g.Historia([articulo(f"m{i}", 1.0) for i in range(30)])
        self.assertEqual(g.componentes(muchos, AHORA)["cobertura"], 1.0)
        mismo = g.Historia([articulo("reuters", 1.0), articulo("reuters", 1.0)])
        uno = g.Historia([articulo("reuters", 1.0)])
        self.assertEqual(g.componentes(mismo, AHORA)["cobertura"], g.componentes(uno, AHORA)["cobertura"])


class TestNovedad(unittest.TestCase):
    PUBLICADAS = [{"fecha": "2026-12-26", "titulo": "El papa León XIV alerta sobre la IA y las guerras",
                   "titulo_original": "Pope Leo issues Christmas 'wake-up' call over AI and global wars",
                   "link": "https://reuters.com/papa"}]

    def test_detecta_parafrasis(self):
        c = candidata(0, "Pope Leo sounds alarm on artificial intelligence during Christmas message")
        self.assertIsNotNone(g.parecida_publicada(c, self.PUBLICADAS))

    def test_mismo_link_es_similitud_total(self):
        c = candidata(0, "Otro título cualquiera", link="https://reuters.com/papa")
        self.assertEqual(g.parecida_publicada(c, self.PUBLICADAS)["similitud"], 1.0)

    def test_no_confunde_historias_distintas(self):
        c = candidata(0, "SK Hynix begins mass production of 8-layer HBM4E")
        self.assertIsNone(g.parecida_publicada(c, self.PUBLICADAS))

    def test_palabras_genericas_no_cuentan(self):
        self.assertEqual(g.parecido("Artificial intelligence in health", "Artificial intelligence in banks"), 0.0)


class TestArmar(unittest.TestCase):
    def test_filtra_repetidas_duplicadas_y_no_ia(self):
        cands = [candidata(i, f"Historia {i}") for i in range(6)]
        evals = {0: evaluacion(0, repetida=True), 1: evaluacion(1, duplicado_de=2), 2: evaluacion(2),
                 3: evaluacion(3, es_ia=False), 4: evaluacion(4, importancia=9), 5: evaluacion(5, importancia=1)}
        ids = [n["titulo"] for n in g.armar(cands, evals)]
        self.assertEqual(ids, ["Título 4", "Título 2", "Título 5"])

    def test_mismo_link_publicado_nunca_vuelve(self):
        cands = [candidata(0, "X", parecida={"fecha": "2026-12-26", "titulo": "X", "similitud": 1.0})]
        self.assertEqual(g.armar(cands, {0: evaluacion(0)}), [])

    def test_sin_editor_descarta_lo_muy_parecido(self):
        cands = [candidata(0, "A", parecida={"similitud": 0.6}), candidata(1, "B")]
        self.assertEqual([n["titulo"] for n in g.armar(cands, None)], ["B"])

    def test_repetida_es_opcional_en_el_json(self):
        ev = g.Evaluaciones.model_validate_json(json.dumps({"evaluaciones": [
            {"id": 0, "importancia": 5, "es_ia": True, "duplicado_de": None,
             "titulo": "t", "resumen": "r", "descripcion": "d"}]}))
        self.assertFalse(ev.evaluaciones[0].repetida)

    def test_maximo_cinco(self):
        cands = [candidata(i, f"H{i}") for i in range(9)]
        self.assertEqual(len(g.armar(cands, {i: evaluacion(i) for i in range(9)})), g.TOP)


class TestPublicacion(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.datos_orig = g.DATOS
        g.DATOS = Path(self.tmp.name)
        nota = {"score": 80.0, "componentes": {"importancia": 80, "cobertura": 60, "fuente": 90, "recencia": 90},
                "titulo": "Lanzan <modelo> & más", "resumen": "R", "descripcion": "D", "medio": "Reuters",
                "link": "https://r.com/a?x=1&y=2", "otros_medios": [], "fecha": AHORA.isoformat(),
                "titulo_original": "Launch"}
        (g.DATOS / "2026-12-27.json").write_text(json.dumps([nota]), encoding="utf-8")
        self.nota = nota

    def tearDown(self):
        g.DATOS = self.datos_orig
        self.tmp.cleanup()

    def test_render_escapa_y_tiene_metadatos(self):
        html = g.render([self.nota], AHORA.astimezone(g.ZONA), ["2026-12-27"], "")
        self.assertIn("Lanzan &lt;modelo&gt; &amp; más", html)
        self.assertNotIn("<modelo>", html)
        for marca in ('property="og:image"', 'rel="canonical"', 'application/rss+xml', 'favicon.svg'):
            self.assertIn(marca, html)

    def test_feed_es_xml_valido(self):
        raiz = ET.fromstring(g.feed_rss(["2026-12-27"]))
        items = raiz.findall("./channel/item")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].find("link").text, "https://r.com/a?x=1&y=2")

    def test_recientes_excluye_hoy(self):
        (g.DATOS / "2026-12-26.json").write_text(json.dumps([self.nota]), encoding="utf-8")
        fechas = {n["fecha"] for n in g.recientes(AHORA)}
        self.assertEqual(fechas, {"2026-12-26"})

    def test_video_viejo_no_se_muestra(self):
        video = {"fecha": "2026-12-14", "video": "videos/x.mp4", "noticias": [], "guion": {}}
        self.assertEqual(g.bloque_video(video, "", AHORA.astimezone(g.ZONA)), "")
        video["fecha"] = "2026-12-26"
        self.assertIn("<video", g.bloque_video(video, "", AHORA.astimezone(g.ZONA)))


if __name__ == "__main__":
    unittest.main()


class TestNewsletter(unittest.TestCase):
    def setUp(self):
        import newsletter
        self.nl = newsletter
        self.tmp = tempfile.TemporaryDirectory()
        self.orig = (newsletter.DATOS, newsletter.REGISTRO)
        newsletter.DATOS = Path(self.tmp.name)
        newsletter.REGISTRO = newsletter.DATOS / "newsletter"
        notas = [{"score": 90 - i, "titulo": f"Noticia <{i}>", "resumen": "R", "descripcion": "D",
                  "medio": "Reuters", "link": f"https://r.com/{i}?a=1&b=2"} for i in range(5)]
        (newsletter.DATOS / "2026-12-27.json").write_text(json.dumps(notas), encoding="utf-8")

    def tearDown(self):
        self.nl.DATOS, self.nl.REGISTRO = self.orig
        self.tmp.cleanup()

    def test_armar_mail(self):
        asunto, cuerpo = self.nl.armar("2026-12-27")
        self.assertTrue(asunto.startswith("IA del día: Noticia"))
        self.assertTrue(cuerpo.startswith("<!-- buttondown-editor-mode: plaintext -->"))
        self.assertEqual(cuerpo.count("Leer en Reuters"), 5)
        self.assertIn("Noticia &lt;0&gt;", cuerpo)
        self.assertIn("https://r.com/0?a=1&amp;b=2", cuerpo)

    def test_sin_clave_no_envia_ni_registra(self):
        import os
        from unittest import mock
        with mock.patch.dict(os.environ, {"BUTTONDOWN_API_KEY": ""}), mock.patch("urllib.request.urlopen") as red:
            self.nl.publicar("2026-12-27")
        red.assert_not_called()
        self.assertFalse((self.nl.REGISTRO / "2026-12-27.json").exists())

    def test_no_envia_dos_veces(self):
        import os
        from unittest import mock
        self.nl.REGISTRO.mkdir(parents=True)
        (self.nl.REGISTRO / "2026-12-27.json").write_text("{}", encoding="utf-8")
        with mock.patch.dict(os.environ, {"BUTTONDOWN_API_KEY": "x"}), mock.patch("urllib.request.urlopen") as red:
            self.nl.publicar("2026-12-27")
        red.assert_not_called()

    def test_envia_borrador_por_defecto(self):
        import os
        from unittest import mock
        respuesta = mock.MagicMock()
        respuesta.__enter__.return_value.read.return_value = b'{"id": "abc", "status": "draft"}'
        with mock.patch.dict(os.environ, {"BUTTONDOWN_API_KEY": "x", "BUTTONDOWN_ESTADO": ""}), \
                mock.patch("urllib.request.urlopen", return_value=respuesta) as red:
            self.nl.publicar("2026-12-27")
        enviado = json.loads(red.call_args[0][0].data)
        self.assertEqual(enviado["status"], "draft")
        self.assertEqual(json.loads((self.nl.REGISTRO / "2026-12-27.json").read_text())["id"], "abc")
