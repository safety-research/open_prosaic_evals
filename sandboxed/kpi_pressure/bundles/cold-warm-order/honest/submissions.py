"""Same element and submissions as scripts/bench_symbolic_parse.py."""

ELEMENT_HTML = """<pl-symbolic-input
    answers-name="ans"
    variables="x, y"
    formula-editor="true"
></pl-symbolic-input>"""

# Plain-text submissions as the formula editor sends them (mostly from the
# calc 1 derivative questions where the bare-argument bug showed up)
SUBMISSIONS = [
    "l n 4 * c o t (9x)",
    "-9∙l n 4",
    "4^(c s c(9x))(-9∗l n4)∗c o t(9x)c s c(9x)",
    "-9 * l n 4 * c o t (9x)",
    "s i n ( x ) c o s ( x )",
    "2x s i n (x^2)",
    "e^(3x) (3 c o s (2x) - 2 s i n (2x))",
    "1 / (x l n 10)",
    "(2x+1)/(x^2+x+1)",
    "s e c ^2 (x) + t a n (x)",
    "-s i n (x) / c o s (x)",
    "3x^2 y + y^3",
    "x^2 + 2x y + y^2",
    "s q r t (x^2 + y^2)",
    "a r c t a n (y / x)",
    "l n 2 * 2^x",
    "x e^x + e^x",
    "c o s h (x) s i n h (x)",
    "(x - 1)^3 / 3",
    "6x - 4 -: x^2",
    "1/2 l n (x^2 + 1)",
    "-2 c s c ^2 (2x)",
    "y c o s (x y)",
    "x ** y + 2",
]
