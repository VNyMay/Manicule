from . import humanities_charts as charts
from . import humanities_diagrams as diagrams
from . import humanities_music as music
from . import humanities_tables as tables
from . import humanities_text as words


class Kit:
    DIRS = {
        "extract",
        "sourceanalysis",
        "causechain",
        "timescale",
        "keypeople",
        "historiography",
        "perspectives",
        "climate",
        "transect",
        "longprofile",
        "windrose",
        "kite",
        "ternary",
        "hydrograph",
        "dtm",
        "spearman",
        "conjugation",
        "declension",
        "motifs",
        "quotebank",
        "closereading",
        "scansion",
        "ipa",
        "translation",
        "chords",
        "chordsheet",
        "musicscale",
        "piano",
        "fifths",
        "setlist",
        "artlabel",
        "visualanalysis",
        "premises",
    }

    def dir_extract(self, args, body, line):
        words.extract(self, body, line)

    def dir_sourceanalysis(self, args, body, line):
        tables.sourceanalysis(self, body, line)

    def dir_causechain(self, args, body, line):
        diagrams.causechain(self, body, line)

    def dir_timescale(self, args, body, line):
        charts.timescale(self, body, line)

    def dir_keypeople(self, args, body, line):
        words.keypeople(self, body, line)

    def dir_historiography(self, args, body, line):
        tables.historiography(self, body, line)

    def dir_perspectives(self, args, body, line):
        tables.perspectives(self, body, line)

    def dir_climate(self, args, body, line):
        charts.climate(self, body, line)

    def dir_transect(self, args, body, line):
        charts.transect(self, body, line)

    def dir_longprofile(self, args, body, line):
        charts.transect(self, body, line, river=True)

    def dir_windrose(self, args, body, line):
        charts.windrose(self, body, line)

    def dir_kite(self, args, body, line):
        charts.kite(self, body, line)

    def dir_ternary(self, args, body, line):
        charts.ternary(self, body, line)

    def dir_hydrograph(self, args, body, line):
        charts.hydrograph(self, body, line)

    def dir_dtm(self, args, body, line):
        charts.dtm(self, body, line)

    def dir_spearman(self, args, body, line):
        tables.spearman(self, body, line)

    def dir_conjugation(self, args, body, line):
        tables.conjugation(self, body, line)

    def dir_declension(self, args, body, line):
        tables.declension(self, body, line)

    def dir_motifs(self, args, body, line):
        tables.motifs(self, body, line)

    def dir_quotebank(self, args, body, line):
        tables.quotebank(self, body, line)

    def dir_closereading(self, args, body, line):
        words.closereading(self, body, line)

    def dir_scansion(self, args, body, line):
        words.scansion(self, body, line)

    def dir_ipa(self, args, body, line):
        tables.ipa(self, body, line)

    def dir_translation(self, args, body, line):
        tables.translation(self, body, line)

    def dir_chords(self, args, body, line):
        music.chords(self, body, line)

    def dir_chordsheet(self, args, body, line):
        words.chordsheet(self, body, line)

    def dir_musicscale(self, args, body, line):
        music.musicscale(self, body, line)

    def dir_piano(self, args, body, line):
        music.piano(self, body, line)

    def dir_fifths(self, args, body, line):
        music.fifths(self, body, line)

    def dir_setlist(self, args, body, line):
        tables.setlist(self, body, line)

    def dir_artlabel(self, args, body, line):
        words.artlabel(self, body, line)

    def dir_visualanalysis(self, args, body, line):
        tables.visualanalysis(self, body, line)

    def dir_premises(self, args, body, line):
        words.premises(self, body, line)
