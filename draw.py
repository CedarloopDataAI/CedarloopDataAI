"""Plot the two checked 80-stop CSVs. No fonts or libraries to download."""

from check import HERE, inspect

yard, plans, _, _, _ = inspect(80)
img = [
    """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 508" width="1200" height="508" role="img" aria-labelledby="title desc">
  <title id="title">Eighty stops, nine trips</title>
  <desc id="desc">From a single depot, the nearest available stop rule creates crossing routes. The shortest plan saves 60.78 km in the same nine trips.</desc>
  <rect width="1200" height="508" fill="#f8f5ec"/>
  <path d="M600 34V474" stroke="#c8c9c0" stroke-width="1.5"/>
  <style>text{font-family:Verdana,Arial,sans-serif;fill:#152c32}.label{font-size:20px;font-weight:700;letter-spacing:1px}.km{font-size:36px;font-weight:700}.small{font-size:17px}</style>"""
]
for x, path, label, colours in [
    (300, plans[0], "Nearest stop that fits", ["#9b4435", "#bd651b", "#96504b", "#d17722"]),
    (900, plans[2], "Shortest plan", ["#007361", "#20688e", "#165045", "#4d7945"]),
]:
    img.append(f'<text x="{x - 260}" y="54" class="label">{label}</text>')
    img.append(
        f'<text x="{x + 258}" y="58" class="km" text-anchor="end">{path["km"]:.2f} km</text>'
    )
    for a in range(-5, 6):
        img.append(f'<path d="M{x + 46 * a} 103v322" stroke="#dfdfd2"/>')
    for b in range(-3, 4):
        img.append(f'<path d="M{x - 258} {264 + b * 46}h516" stroke="#dfdfd2"/>')

    def point(i, x=x):
        a, b = yard.xy[i]
        return f"{x + a * 23 / 1e6:.2f},{264 - b * 23 / 1e6:.2f}"

    for k, trip in enumerate(path["routes"]):
        points = " ".join(point(j) for j in trip)
        colour = colours[k % len(colours)]
        img.append(
            f'<polyline points="{points}" fill="none" stroke="{colour}" stroke-width="3.2" stroke-linejoin="round"/>'
        )
    for k, trip in enumerate(path["routes"]):
        colour = colours[k % len(colours)]
        for j in trip[1:-1]:
            a, b = point(j).split(",")
            img.append(
                f'<circle cx="{a}" cy="{b}" r="5.5" fill="{colour}" stroke="#f8f5ec" stroke-width="2"/>'
            )
    img.append(
        f'<path d="M{x} 251l13 13-13 13-13-13z" fill="#142834" stroke="white" stroke-width="2.6"/>'
    )
    img.append(f'<path d="M{x - 256} 458v9h115v-9" fill="none" stroke="#152c32" stroke-width="2"/>')
    img.append(f'<text class="small" x="{x - 128}" y="471">5 km</text>')
    img.append(
        f'<text class="small" x="{x + 256}" y="471" text-anchor="end">9 trips · 42 units per trip max</text>'
    )
img.append("</svg>")
(HERE / "trips.svg").write_text("\n".join(img) + "\n", encoding="utf-8")
