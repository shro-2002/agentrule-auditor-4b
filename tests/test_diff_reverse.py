from diff_reverse import reverse_diff

FIX = """diff --git a/src/a.py b/src/a.py
--- a/src/a.py
+++ b/src/a.py
@@ -10,3 +10,3 @@ def run():
     x = 1
-    print(x)
+    log.info(x)
     return x"""


def test_reversed_fix_adds_the_violating_line():
    rev = reverse_diff(FIX).splitlines()
    assert "+    print(x)" in rev and "-    log.info(x)" in rev
    assert rev[1] == "--- b/src/a.py" and rev[2] == "+++ a/src/a.py"
    assert rev[3] == "@@ -10,3 +10,3 @@ def run():"


def test_reversing_twice_is_identity():
    assert reverse_diff(reverse_diff(FIX)) == FIX
