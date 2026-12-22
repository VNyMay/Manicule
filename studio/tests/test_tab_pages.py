import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

from lib import checks, tabs  # noqa: E402

START = "title: Words\ncontents: no\ncover: no\n\n%% tab: Main\n\n# One\n\nalpha beta gamma\n\n# References\n\nleft out\n\n"


def counted(tail):
    path = Path(tempfile.mkdtemp(prefix="manicule-tabs-")) / "Words.txt"
    path.write_text(START + tail, encoding="utf-8")
    return checks.run(path, START + tail)["words"]


def test_words_in_a_printed_tab_count_after_the_references():
    base = counted("")
    cases = {
        "a tab on a new page": ("%% tab: Two {page=new}\n\nfour five\n", 2),
        "a tab that follows on": ("%% tab: Two\n\nfour five\n", 2),
        "a tab with its own heading": ("%% tab: Two {page=new}\n\n# Two\n\nfour five\n", 3),
        "a tab with its own references": ("%% tab: Two {page=new}\n\nfour five\n\n# References\n\nleft out\n", 2),
        "a tab that is not printed": ("%% tab: Two {print=no}\n\nfour five\n", 0),
        "a tab of appendices": ("%% tab: Two {page=new}\n\n# Appendix A\n\nfour five\n", 0),
    }
    wrong = {name: (counted(tail) - base, more) for name, (tail, more) in cases.items() if counted(tail) - base != more}
    assert not wrong, f"words added by a tab (got, wanted): {wrong}"


def test_a_new_page_only_where_there_is_something_before_it():
    def starts(text):
        return [line for line in tabs.printed_lines(text.splitlines()) if line.startswith(":::")]

    assert starts("%% tab: One\n\nwords\n\n%% tab: Two {page=new}\n\nmore\n") == [":::tabstart new"]
    assert starts("%% tab: One\n\nwords\n\n%% tab: Two\n\nmore\n") == [":::tabstart"]
    assert starts("%% tab: One\n\n%% tab: Two {page=new}\n\nmore\n") == []
    assert starts("%% tab: One {print=no}\n\nwords\n\n%% tab: Two {page=new}\n\nmore\n") == []


TESTS = [test_words_in_a_printed_tab_count_after_the_references, test_a_new_page_only_where_there_is_something_before_it]


def main():
    failed = 0
    for test in TESTS:
        try:
            test()
            print(f"  pass  {test.__name__}", flush=True)
        except Exception as error:
            failed += 1
            print(f"  FAIL  {test.__name__}  {type(error).__name__}: {error}", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
