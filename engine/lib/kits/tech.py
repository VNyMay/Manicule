from . import techcode, techcs, techdata, techeng, techrail, techsoft
from .techbase import run

BLOCKS = {
    "diff": (techcode.DIFF_KEYS, techcode.build_diff),
    "codecompare": (techcode.COMPARE_KEYS, techcode.build_compare),
    "annotated": (techcode.ANNOTATED_KEYS, techcode.build_annotated),
    "filetree": (techcode.TREE_KEYS, techcode.build_filetree),
    "shortcuts": (techcode.SHORTCUT_KEYS, techcode.build_shortcuts),
    "commands": (techcode.COMMAND_KEYS, techcode.build_commands),
    "endpoint": (techcode.ENDPOINT_KEYS, techcode.build_endpoint),
    "sql": (techcode.SQL_KEYS, techcode.build_sql),
    "changelog": (techcode.CHANGELOG_KEYS, techcode.build_changelog),
    "regex": (techrail.REGEX_KEYS, techrail.build_regex),
    "grammar": (techrail.GRAMMAR_KEYS, techrail.build_grammar),
    "testcases": (techsoft.TEST_KEYS, techsoft.build_testcases),
    "requirements": (techsoft.REQ_KEYS, techsoft.build_requirements),
    "traceability": (techsoft.TRACE_KEYS, techsoft.build_traceability),
    "userstory": (techsoft.STORY_KEYS, techsoft.build_userstory),
    "usecase": (techsoft.USECASE_KEYS, techsoft.build_usecase),
    "dbtable": (techsoft.DB_KEYS, techsoft.build_dbtable),
    "kmap": (techcs.KMAP_KEYS, techcs.build_kmap),
    "automaton": (techcs.AUTOMATON_KEYS, techcs.build_automaton),
    "tape": (techcs.TAPE_KEYS, techcs.build_tape),
    "memory": (techcs.MEMORY_KEYS, techcs.build_memory),
    "bitfield": (techcs.BITFIELD_KEYS, techcs.build_bitfield),
    "binarith": (techcs.ARITH_KEYS, techcs.build_binarith),
    "ieee754": (techcs.FLOAT_KEYS, techcs.build_float),
    "trie": (techcs.TRIE_KEYS, techcs.build_trie),
    "huffman": (techcs.HUFFMAN_KEYS, techcs.build_huffman),
    "dptable": (techcs.DP_KEYS, techcs.build_dptable),
    "complexity": (techcs.COMPLEXITY_KEYS, techcs.build_complexity),
    "scheduling": (techcs.SCHED_KEYS, techcs.build_scheduling),
    "paging": (techcs.PAGING_KEYS, techcs.build_paging),
    "subnet": (techcs.SUBNET_KEYS, techcs.build_subnet),
    "timing": (techeng.TIMING_KEYS, techeng.build_timing),
    "pinout": (techeng.PINOUT_KEYS, techeng.build_pinout),
    "bom": (techeng.BOM_KEYS, techeng.build_bom),
    "resistor": (techeng.RESISTOR_KEYS, techeng.build_resistor),
    "controlloop": (techeng.LOOP_KEYS, techeng.build_controlloop),
    "confusion": (techdata.CONFUSION_KEYS, techdata.build_confusion),
    "metrics": (techdata.METRICS_KEYS, techdata.build_metrics),
}


def handler(name):
    block_keys, build = BLOCKS[name]

    def method(self, args, body, line):
        run(self, body, line, block_keys, lambda job: build(job, args))

    method.__name__ = f"dir_{name}"
    return method


class Kit:
    DIRS = set(BLOCKS)
    PIP = [("railroad", "railroad-diagrams<4", False)]


for _name in BLOCKS:
    setattr(Kit, f"dir_{_name}", handler(_name))
