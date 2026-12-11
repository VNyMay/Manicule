from . import sciences_chem as chem
from . import sciences_bio as bio
from . import sciences_lab as lab
from . import sciences_phys as phys

BLOCKS = {
    "periodictable": lambda doc, args, body, line: chem.draw_periodictable(
        doc, body, line
    ),
    "element": chem.draw_element,
    "electrons": chem.draw_electrons,
    "phscale": lambda doc, args, body, line: chem.draw_phscale(doc, body, line),
    "spectrum": lambda doc, args, body, line: chem.draw_spectrum(doc, body, line),
    "boltzmann": lambda doc, args, body, line: chem.draw_boltzmann(doc, body, line),
    "heatingcurve": lambda doc, args, body, line: chem.draw_heatingcurve(
        doc, body, line
    ),
    "chromatogram": lambda doc, args, body, line: chem.draw_chromatogram(
        doc, body, line
    ),
    "reactionscheme": lambda doc, args, body, line: chem.draw_reactionscheme(
        doc, body, line
    ),
    "dilution": lambda doc, args, body, line: chem.draw_dilution(doc, body, line),
    "raydiagram": lambda doc, args, body, line: phys.draw_raydiagram(doc, body, line),
    "refraction": lambda doc, args, body, line: phys.draw_refraction(doc, body, line),
    "motiongraphs": lambda doc, args, body, line: phys.draw_motiongraphs(
        doc, body, line
    ),
    "fieldlines": lambda doc, args, body, line: phys.draw_fieldlines(doc, body, line),
    "standingwave": lambda doc, args, body, line: phys.draw_standingwave(
        doc, body, line
    ),
    "emspectrum": lambda doc, args, body, line: phys.draw_emspectrum(doc, body, line),
    "energylevels": lambda doc, args, body, line: phys.draw_energylevels(
        doc, body, line
    ),
    "energyflow": lambda doc, args, body, line: phys.draw_energyflow(doc, body, line),
    "halflife": lambda doc, args, body, line: phys.draw_halflife(doc, body, line),
    "decaychain": lambda doc, args, body, line: phys.draw_decaychain(doc, body, line),
    "constants": lambda doc, args, body, line: phys.draw_constants(doc, body, line),
    "siunits": lambda doc, args, body, line: phys.draw_siunits(doc, body, line),
    "uncertainty": lambda doc, args, body, line: phys.draw_uncertainty(doc, body, line),
    "cladogram": lambda doc, args, body, line: bio.draw_cladogram(doc, body, line),
    "codons": lambda doc, args, body, line: bio.draw_codons(doc, body, line),
    "protein": bio.draw_protein,
    "cellcycle": lambda doc, args, body, line: bio.draw_cellcycle(doc, body, line),
    "krebs": lambda doc, args, body, line: bio.draw_krebs(doc, body, line),
    "calvin": lambda doc, args, body, line: bio.draw_calvin(doc, body, line),
    "dichotomouskey": lambda doc, args, body, line: bio.draw_dichotomouskey(
        doc, body, line
    ),
    "enzyme": lambda doc, args, body, line: bio.draw_enzyme(doc, body, line),
    "popgrowth": lambda doc, args, body, line: bio.draw_popgrowth(doc, body, line),
    "gel": lambda doc, args, body, line: bio.draw_gel(doc, body, line),
    "hazards": lambda doc, args, body, line: lab.draw_hazards(doc, body, line),
    "riskassessment": lambda doc, args, body, line: lab.draw_riskassessment(
        doc, body, line
    ),
    "variables": lambda doc, args, body, line: lab.draw_variables(doc, body, line),
    "results": lambda doc, args, body, line: lab.draw_results(doc, body, line),
    "planets": lambda doc, args, body, line: lab.draw_planets(doc, body, line),
    "earthlayers": lambda doc, args, body, line: lab.draw_earthlayers(doc, body, line),
}


def handler(name):
    def run(self, args, body, line):
        BLOCKS[name](self, args, body, line)

    return run


class Kit:
    DIRS = set(BLOCKS)


for _name in BLOCKS:
    setattr(Kit, f"dir_{_name}", handler(_name))
