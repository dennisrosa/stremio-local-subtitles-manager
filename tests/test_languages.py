import unittest

from slsm.languages import (
    ALIASES,
    DEFAULT_LANGUAGE,
    LANGUAGE_COUNTRIES,
    detect_language,
    resolve_language,
)


class DetectLanguageTest(unittest.TestCase):
    def assertLanguage(self, expected, *filenames):
        for filename in filenames:
            with self.subTest(filename=filename):
                self.assertEqual(detect_language(filename), expected)

    def test_default_is_english(self):
        self.assertEqual(DEFAULT_LANGUAGE, "eng")

    def test_three_letter_codes(self):
        self.assertLanguage(
            "eng", "Movie.eng.srt", "Movie.ENG.srt", "Movie.eng.forced.srt"
        )
        self.assertLanguage(
            "ger", "Movie.ger.srt", "Movie.deu.srt", "Movie.GER.SDH.srt"
        )
        self.assertLanguage("ita", "Movie.ita.srt")
        self.assertLanguage("jpn", "Movie.jpn.srt")
        self.assertLanguage("rus", "Movie.rus.srt")
        self.assertLanguage("kor", "Movie.kor.srt")
        self.assertLanguage("fre", "Movie.fre.srt")

    def test_two_letter_codes(self):
        self.assertLanguage(
            "eng", "Movie.en.srt", "Movie.en.forced.srt", "Movie.en.hi.srt"
        )
        self.assertLanguage("por", "Movie.pt.srt")
        self.assertLanguage("spa", "Movie.es.srt")
        self.assertLanguage("fre", "Movie.fr.srt")
        self.assertLanguage("ger", "Movie.de.srt", "Movie.DE.srt")
        self.assertLanguage("ita", "Movie.it.srt")
        self.assertLanguage("nor", "Movie.no.srt")

    def test_full_names_and_portuguese_names(self):
        self.assertLanguage(
            "eng", "Movie.English.srt", "Movie.English.SDH.srt"
        )
        self.assertLanguage(
            "por",
            "Movie.Portuguese.srt",
            "Movie.Português.srt",
            "Movie.Portugues.srt",
            "Movie.Brazilian.srt",
        )
        self.assertLanguage(
            "spa", "Movie.Spanish.srt", "Movie.Español.srt", "Movie.Castellano.srt"
        )
        self.assertLanguage(
            "fre", "Movie.French.srt", "Movie.Français.srt", "Movie.TrueFrench.srt"
        )
        self.assertLanguage(
            "ger", "Movie.German.srt", "Movie.Deutsch.srt", "Movie.Alemão.srt"
        )
        self.assertLanguage("ita", "Movie.Italiano.srt")
        self.assertLanguage("jpn", "Movie.Japonês.srt")
        self.assertLanguage("chi", "Movie.Chinese.srt", "Movie.Mandarim.srt")

    def test_region_tags(self):
        self.assertLanguage("por", "Movie.pt-BR.srt", "Movie.ptbr.srt")
        self.assertLanguage("eng", "Movie.en-US.srt", "Movie.en-GB.srt")
        self.assertLanguage("spa", "Movie.es-MX.srt", "Movie.es-LA.srt")
        self.assertLanguage("chi", "Movie.zh-Hans.srt", "Movie.zh-TW.srt")
        self.assertLanguage("srp", "Movie.sr-Latn.srt")

    def test_release_aliases(self):
        self.assertLanguage("fre", "Movie.vostfr.srt", "Movie.VFF.srt")
        self.assertLanguage("spa", "Movie.Latino.srt")
        self.assertLanguage("por", "Movie.POB.srt")

    def test_untagged_names_return_none(self):
        self.assertLanguage(
            None,
            "Inception.srt",
            "Movie.2019.1080p.WEB-DL.DDP5.1.H.265.srt",
            "Movie.2019.2160p.BluRay.x265-TERMiNAL.srt",
            "Movie.2019.1080p.BluRay.x264-GRP.srt",
        )

    def test_titles_are_not_mistaken_for_tags(self):
        # Substring heuristics used to classify these as spa / fre / eng / ita.
        self.assertLanguage(None, "Spartacus.S01E01.srt")
        self.assertLanguage(None, "Free.Guy.srt")
        self.assertLanguage(None, "The.Green.Knight.srt")
        self.assertLanguage(None, "It.srt")
        self.assertLanguage(None, "It.2017.1080p.BluRay.x264-GRP.srt")
        self.assertLanguage(None, "The.French.Connection.1971.srt")
        self.assertLanguage(None, "May.2019.srt")

    def test_real_tag_after_tricky_title(self):
        self.assertLanguage("ger", "Spartacus.S01E01.German.srt")
        self.assertLanguage("fre", "Free.Guy.French.srt")
        self.assertLanguage("ger", "The.Green.Knight.German.srt")
        self.assertLanguage("por", "The.French.Connection.1971.pt-BR.srt")

    def test_tag_must_be_near_the_end(self):
        self.assertLanguage(None, "Movie.German.1080p.srt")
        self.assertLanguage("ger", "Movie.2019.1080p.German.srt")
        self.assertLanguage("por", "Movie.pt-BR.forced.srt")

    def test_accented_names(self):
        self.assertLanguage("por", "Filme - Ação (2019).PT-BR.srt")

    def test_resolve_language(self):
        self.assertEqual(resolve_language("pt-BR"), "por")
        self.assertEqual(resolve_language("English"), "eng")
        self.assertEqual(resolve_language("ger"), "ger")
        with self.assertRaises(ValueError):
            resolve_language("klingon")

    def test_every_canonical_language_has_a_flag_entry(self):
        self.assertEqual(set(LANGUAGE_COUNTRIES), set(ALIASES.values()))

    def test_flag_countries(self):
        self.assertEqual(LANGUAGE_COUNTRIES["por"], "br")
        self.assertEqual(LANGUAGE_COUNTRIES["eng"], "us")
        self.assertEqual(LANGUAGE_COUNTRIES["ger"], "de")
        self.assertEqual(LANGUAGE_COUNTRIES["cat"], "es-ct")
        self.assertIsNone(LANGUAGE_COUNTRIES["lat"])


if __name__ == "__main__":
    unittest.main()
