"""Draw docs/star-schema.svg from docs/star-schema.dbml, so the picture cannot drift from the design.

Usage: python docs/draw_star_schema.py
"""

import re
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
NIGHT, PAPER, BLUE, GREY, RULE = "#13162e", "#f4efe2", "#2f62b8", "#4b4d6b", "#d8d0bd"
WIDTH, ROW, HEAD = 400, 34, 58
# Top left corner of each table. The fact sits in the middle, the dimensions around it.
PLACES = {
    "dim_date": (60, 150),
    "dim_payment_type": (60, 640),
    "fact_trips": (600, 150),
    "dim_weather_hour": (1140, 150),
    "dim_zone": (1140, 640),
}


def parse(text):
    tables, links = {}, []
    for name, body in re.findall(r"Table (\w+) \{\n(.*?)\n\}", text, re.S):
        tables[name] = []
        for line in body.splitlines():
            column, kind, options = re.match(r"\s*(\w+) (\w+)\s*(.*)", line).groups()
            tables[name].append((column, kind, "pk" in options, "ref:" in options))
            if target := re.search(r"ref: > (\w+)\.(\w+)", options):
                links.append((name, column, *target.groups()))
    return tables, links


def middle(tables, table, column):
    row = [c[0] for c in tables[table]].index(column)
    return PLACES[table][1] + HEAD + row * ROW + ROW / 2


def draw(tables, links):
    out = []
    for index, (table, column, other, key) in enumerate(links):
        left = PLACES[other][0] < PLACES[table][0]
        x1 = PLACES[table][0] + (0 if left else WIDTH)
        x2 = PLACES[other][0] + (WIDTH if left else 0)
        y1, y2 = middle(tables, table, column), middle(tables, other, key)
        bend = (x1 + x2) / 2 + (index - 2) * 9
        out.append(f'<path d="M{x1} {y1}H{bend}V{y2}H{x2}" fill="none" stroke="{BLUE}" stroke-width="3"/>')
        out.append(f'<circle cx="{x2}" cy="{y2}" r="7" fill="{BLUE}"/>')
    for name, columns in tables.items():
        x, y = PLACES[name]
        height = HEAD + len(columns) * ROW + 10
        color = BLUE if name.startswith("fact") else NIGHT
        out.append(f'<rect x="{x}" y="{y}" width="{WIDTH}" height="{height}" rx="10" fill="#fffdf7" stroke="{color}" stroke-width="3"/>')
        out.append(f'<path d="M{x} {y + 48}V{y + 10}a10 10 0 0 1 10-10h{WIDTH - 20}a10 10 0 0 1 10 10v38z" fill="{color}"/>')
        out.append(f'<text x="{x + 18}" y="{y + 33}" fill="{PAPER}" font-weight="700" font-size="23">{name}</text>')
        for row, (column, kind, is_key, is_link) in enumerate(columns):
            ty = y + HEAD + row * ROW + 24
            weight = 700 if is_key or is_link else 400
            mark = " (key)" if is_key else ""
            out.append(f'<text x="{x + 18}" y="{ty}" fill="{NIGHT}" font-weight="{weight}">{escape(column + mark)}</text>')
            out.append(f'<text x="{x + WIDTH - 18}" y="{ty}" fill="{GREY}" text-anchor="end" font-size="17">{kind}</text>')
    return "\n".join(out)


def main():
    tables, links = parse((HERE / "star-schema.dbml").read_text())
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 900" font-family="Inter, Arial, sans-serif" font-size="19">
<title>Star schema: one fact table and four dimensions</title>
<rect width="1600" height="900" fill="{PAPER}"/>
<text x="60" y="72" font-family="Fraunces, Georgia, serif" font-weight="600" font-size="42" fill="{NIGHT}">One row per taxi ride</text>
<text x="60" y="110" fill="{GREY}" font-size="21">fact_trips holds the numbers. The four dimensions describe them.</text>
{draw(tables, links)}
</svg>
"""
    (HERE / "star-schema.svg").write_text(svg)
    print("drawn:", len(tables), "tables,", len(links), "links")


if __name__ == "__main__":
    main()
