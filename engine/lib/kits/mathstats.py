from . import mathstats_alg as alg
from . import mathstats_curves as curves
from . import mathstats_geom as geom
from . import mathstats_plot as plot
from . import mathstats_stats as stats


class Kit:
    DIRS = {
        "plot",
        "piecewise",
        "parametric",
        "polarplot",
        "region",
        "slopefield",
        "triggraph",
        "unitcircle",
        "seqplot",
        "riemann",
        "histogram",
        "cumfreq",
        "freqtable",
        "twoway",
        "regression",
        "summarystats",
        "probdist",
        "binomial",
        "poisson",
        "tdist",
        "chisquare",
        "chitest",
        "confidence",
        "hypothesis",
        "samplespace",
        "matrix",
        "simultaneous",
        "working",
        "longdivision",
        "columnmethod",
        "factortree",
        "valuetable",
        "formulas",
        "fractionwall",
        "numbergrid",
        "geometry",
        "solid",
        "net",
        "bearings",
        "transformation",
        "argand",
    }

    def dir_plot(self, args, body, line):
        plot.draw_graph(self, body, line)

    def dir_piecewise(self, args, body, line):
        plot.draw_graph(self, body, line, piecewise=True)

    def dir_parametric(self, args, body, line):
        curves.draw_parametric(self, body, line)

    def dir_polarplot(self, args, body, line):
        curves.draw_polar(self, body, line)

    def dir_region(self, args, body, line):
        curves.draw_region(self, body, line)

    def dir_slopefield(self, args, body, line):
        curves.draw_slopefield(self, body, line)

    def dir_triggraph(self, args, body, line):
        curves.draw_trig(self, body, line)

    def dir_unitcircle(self, args, body, line):
        curves.draw_unitcircle(self, body, line)

    def dir_seqplot(self, args, body, line):
        curves.draw_seqplot(self, body, line)

    def dir_riemann(self, args, body, line):
        curves.draw_riemann(self, body, line)

    def dir_histogram(self, args, body, line):
        stats.draw_histogram(self, body, line)

    def dir_cumfreq(self, args, body, line):
        stats.draw_cumfreq(self, body, line)

    def dir_freqtable(self, args, body, line):
        stats.draw_freqtable(self, body, line)

    def dir_twoway(self, args, body, line):
        stats.draw_twoway(self, body, line)

    def dir_regression(self, args, body, line):
        stats.draw_regression(self, body, line)

    def dir_summarystats(self, args, body, line):
        stats.draw_summary(self, body, line)

    def dir_probdist(self, args, body, line):
        stats.draw_probdist(self, body, line)

    def dir_binomial(self, args, body, line):
        stats.draw_discrete(self, body, line, "binomial")

    def dir_poisson(self, args, body, line):
        stats.draw_discrete(self, body, line, "poisson")

    def dir_tdist(self, args, body, line):
        stats.draw_continuous(self, body, line, "tdist")

    def dir_chisquare(self, args, body, line):
        stats.draw_continuous(self, body, line, "chisquare")

    def dir_chitest(self, args, body, line):
        stats.draw_chitest(self, body, line)

    def dir_confidence(self, args, body, line):
        stats.draw_confidence(self, body, line)

    def dir_hypothesis(self, args, body, line):
        stats.draw_hypothesis(self, body, line)

    def dir_samplespace(self, args, body, line):
        stats.draw_samplespace(self, body, line)

    def dir_matrix(self, args, body, line):
        alg.draw_matrix(self, body, line)

    def dir_simultaneous(self, args, body, line):
        alg.draw_simultaneous(self, body, line)

    def dir_working(self, args, body, line):
        alg.draw_working(self, body, line)

    def dir_longdivision(self, args, body, line):
        alg.draw_longdivision(self, body, line)

    def dir_columnmethod(self, args, body, line):
        alg.draw_columnmethod(self, body, line)

    def dir_factortree(self, args, body, line):
        alg.draw_factortree(self, body, line)

    def dir_valuetable(self, args, body, line):
        alg.draw_valuetable(self, body, line)

    def dir_formulas(self, args, body, line):
        alg.draw_formulas(self, body, line)

    def dir_fractionwall(self, args, body, line):
        alg.draw_fractionwall(self, body, line)

    def dir_numbergrid(self, args, body, line):
        alg.draw_numbergrid(self, body, line)

    def dir_geometry(self, args, body, line):
        geom.draw_geometry(self, body, line)

    def dir_solid(self, args, body, line):
        geom.draw_solid(self, body, line)

    def dir_net(self, args, body, line):
        geom.draw_net(self, body, line)

    def dir_bearings(self, args, body, line):
        geom.draw_bearings(self, body, line)

    def dir_transformation(self, args, body, line):
        geom.draw_transformation(self, body, line)

    def dir_argand(self, args, body, line):
        geom.draw_argand(self, body, line)
