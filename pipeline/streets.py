"""What the survey says about roads, and the ground levelled for them.

The bare-earth survey is right to a few centimetres, but roads drawn over it tilt and undulate: they are a little off its
banks and quays, and its points are 5 m apart. So the ground gives way to the streets, as it does in reality: along a street the
profile is smooth, across it the ground is level, and the bank down to the natural ground begins behind the pavement.
Bridges belong to the same profile, so there is no step at their ends. Where a street passes right beside the end of a bridge, points
5 m apart cannot follow both: the bridge goes on over the first metres of the street it leads to.
"""

from functools import lru_cache

import numpy as np
import shapely

import fetch
from fetch import CELL, GRID, MARGIN

TRUSTED = 1.0  # the ground survey wins over road altitudes up to this difference
BANK = 18  # metres from a road to the foot of its embankment
ABUTMENT = 8  # metres from a bridge where road altitudes count in full
RAMP = 0.1  # further away, what they add to the ground shrinks by this much per metre
HIGHEST = 12  # metres, the most they may add

REACH = 160  # metres looked at around a cell, so that neighbouring cells come to the same heights at the border
STEP = 2.5  # metres between two points of a street
SHORTEST = 60  # metres: shorter waves are smoothed out along a street, longer ones are hills
SHOULDER = 4  # metres beside a street that are level with it
FOOT = 12  # metres beside a street where the natural ground begins
UNSURE = 7.5  # metres before a bridge where the survey already falls to what is below
FAR = 8  # metres: a bridge further than this from the street it lands on is another structure
BESIDE = 14  # metres from the end of a bridge to a street below that is in the way
BELOW = 1.5  # metres, the least difference in height for it to be below
CLEAR = 9  # metres from its edge to where the ground of the upper street begins
LONGEST = 25  # metres, the most a bridge is lengthened
FADE = 100  # metres along a bridge over which it comes back to its surveyed altitude
STRAIGHT = 0.7  # cosine of the sharpest turn at which a street goes on through a junction


def drivable(road: dict) -> bool:
    return road["acces_vehicule_leger"] != "Physiquement impossible" and road["nature"] not in ("Sentier", "Escalier", "Chemin")


def width(road: dict) -> float:
    return max(road["largeur_de_chaussee"] or 4, 3) if drivable(road) else 2


def level(feature: dict) -> int:
    value = feature["properties"].get("position_par_rapport_au_sol") or "0"
    return int(value) if value.lstrip("-").isdigit() else 0


def pedestrian(road: dict) -> bool:
    return road["acces_vehicule_leger"] == "Restreint aux ayants droit"


@lru_cache
def levelled(x: int, y: int) -> tuple[np.ndarray, dict[str, np.ndarray], dict[str, list[dict]]]:
    """The heights of fetch.terrain, with embankments behind bridges and level streets. The drivable bridges, by identifier:
    distances from their beginning, and altitudes there. And the streets on which a bridge goes on, by identifier, in parts."""
    cells = [(x + i * CELL, y + j * CELL) for i in (-1, 0, 1) for j in (-1, 0, 1)]
    cells = [cell for cell in cells if cell == (x, y) or fetch.on_disk("troncon_de_route", *cell) and fetch.on_disk("terrain", *cell)]
    ground = Window(x - REACH, y - REACH, CELL + 2 * REACH, cells)
    near = shapely.box(ground.x, ground.y, ground.x + ground.size, ground.y + ground.size)
    roads = {f["properties"]["cleabs"]: f for cell in cells for f in fetch.features("troncon_de_route", *cell) if not f["properties"]["fictif"]}
    roads = [roads[key] for key in sorted(roads)]  # the same order from every cell
    roads = [f for f in roads if near.intersects(shapely.geometry.shape(f["geometry"]))]
    parts = lengthen_bridges(ground, roads)
    roads = [part for f in roads for part in parts.get(f["properties"]["cleabs"], [f])]
    ground.heights = ground.heights + embankments(ground, roads)
    decks = level_streets(ground, [f for f in roads if level(f) >= 0 and drivable(f["properties"])])
    first, last = (REACH - MARGIN) // GRID, (REACH + CELL + MARGIN) // GRID + 1
    return ground.heights[first:last, first:last], decks, parts


class Window:
    """Bare-earth heights of a square that spreads over several cells."""

    def __init__(self, x: int, y: int, size: int, cells: list[tuple[int, int]]):
        self.x, self.y, self.size = x, y, size
        count = size // GRID + 1
        self.heights = np.full((count, count), np.nan)
        for east, north in cells:
            row, column = (north - MARGIN - y) // GRID, (east - MARGIN - x) // GRID
            known = fetch.terrain(east, north)
            top, left = max(row, 0), max(column, 0)
            part = known[top - row:count - row, left - column:count - column]
            self.heights[top:top + part.shape[0], left:left + part.shape[1]] = part
        self.known = ~np.isnan(self.heights)
        self.heights[~self.known] = np.nanmean(self.heights)  # outside the city: never built
        rows, columns = np.indices(self.heights.shape)
        self.lattice = np.column_stack([x + columns.ravel() * GRID, y + rows.ravel() * GRID]).astype(float)

    def weights(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """The four lattice points around each point, and what each of them counts for its height."""
        count = len(self.heights)
        column, row = (points[:, 0] - self.x) / GRID, (points[:, 1] - self.y) / GRID
        i, j = np.clip(np.floor(row).astype(int), 0, count - 2), np.clip(np.floor(column).astype(int), 0, count - 2)
        v, u = row - i, column - j
        first = i * count + j
        return (np.column_stack([first, first + 1, first + count, first + count + 1]),
                np.column_stack([(1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v]))

    def height(self, points: np.ndarray) -> np.ndarray:
        nodes, share = self.weights(points)
        return (self.heights.ravel()[nodes] * share).sum(1)


def lengthen_bridges(ground: Window, roads: list[dict]) -> dict[str, list[dict]]:
    """Where another street passes below, right beside the end of a bridge: the street the bridge leads to, cut in two, its first metres raised."""
    roads = [f for f in roads if level(f) >= 0 and drivable(f["properties"])]
    lines = [shapely.force_2d(shapely.geometry.shape(f["geometry"])) for f in roads]
    corner = lambda point: tuple(np.round(point, 1))
    landings = {corner(line.coords[k]) for f, line in zip(roads, lines) if level(f) > 0 for k in (0, -1)}
    low = [k for k, f in enumerate(roads) if level(f) == 0]
    tree = shapely.STRtree([lines[k] for k in low])
    height = lambda points: ground.height(np.clip(np.atleast_2d(points), (ground.x, ground.y), (ground.x + ground.size, ground.y + ground.size)))
    found = {}
    for k in low:
        line, cuts = lines[k], [0.0, lines[k].length]
        for end in (0, 1):
            here = shapely.Point(line.coords[-end])
            if corner(here.coords[0]) not in landings:
                continue
            marks = np.arange(0, min(LONGEST, line.length) + 0.5)
            along = shapely.line_interpolate_point(line, np.clip(line.length - marks if end else marks, 0, line.length))
            upper = height(shapely.get_coordinates(along)).max()
            near = [low[j] for j in tree.query(here, predicate="dwithin", distance=BESIDE)]
            below = [shapely.buffer(lines[j], width(roads[j]["properties"]) / 2) for j in near
                     if lines[j].distance(here) > 1 and height(lines[j].interpolate(lines[j].project(here)).coords[0])[0] < upper - BELOW]
            if below:
                free = np.minimum(shapely.distance(along, shapely.union_all(below)), CLEAR)
                cuts[end] = line.length - marks[free.argmax()] if end else marks[free.argmax()]
        if cuts == [0.0, line.length]:
            continue
        if cuts[1] - cuts[0] < 2:  # no ground left in between
            cuts = [line.length, line.length]
        spans = [(0.0, cuts[0], "1"), (cuts[0], cuts[1], "0"), (cuts[1], line.length, "1")]
        found[roads[k]["properties"]["cleabs"]] = [part(roads[k], *span) for span in spans if span[1] - span[0] > 0.5]
    return found


def part(road: dict, start: float, end: float, height: str) -> dict:
    """What lies between two distances along a road, on the ground ("0") or raised ("1")."""
    points = shapely.get_coordinates(shapely.geometry.shape(road["geometry"]), include_z=True)
    along = np.append(0, np.cumsum(np.linalg.norm(np.diff(points[:, :2], axis=0), axis=1)))
    every = np.concatenate([[start], along[(along > start + 0.01) & (along < end - 0.01)], [end]])
    line = shapely.LineString(np.column_stack([np.interp(every, along, points[:, k]) for k in range(3)]))
    facts = road["properties"] | {"cleabs": f"{road['properties']['cleabs']} {start:.0f}", "position_par_rapport_au_sol": height}
    return road | {"geometry": shapely.geometry.mapping(line), "properties": facts}


def embankments(ground: Window, roads: list[dict]) -> np.ndarray:
    """The bare-earth survey removes bridge abutments. Raise the ground to the surveyed altitude of the roads there.

    Only there: elsewhere the survey is right, and road altitudes are often metres too high. So it is under a bridge, where the
    altitude given for the street is sometimes that of the bridge."""
    points, under = [], []
    bridges = [shapely.force_2d(shapely.geometry.shape(f["geometry"])) for f in roads if level(f) > 0]
    tree = shapely.STRtree(bridges)
    for feature in roads:
        line = shapely.geometry.shape(feature["geometry"])
        if level(feature) == 0 and line.has_z:
            along = shapely.line_interpolate_point(line, np.arange(0, line.length, 4))
            points.append(shapely.get_coordinates(along, include_z=True))
            above = shapely.union_all([bridges[k] for k in tree.query(shapely.force_2d(line), predicate="crosses")])
            under.append(shapely.dwithin(along, above, BANK))
    raised = np.zeros(ground.heights.shape)
    if not points or not bridges:
        return raised
    points, under = np.concatenate(points), np.concatenate(under)
    known = points[:, 2] > -100  # -1000 means unknown
    points, under = points[known], under[known]
    missing = points[:, 2] - ground.height(points[:, :2])
    missing = np.where((missing > TRUSTED) & (missing < HIGHEST) & ~under, np.minimum(missing, 2 * (missing - TRUSTED)), 0)

    lattice = shapely.points(ground.lattice)
    # The nearest road decides, so a road passing under the bridge keeps its own level.
    (which, nearest), distance = shapely.STRtree(shapely.points(points[:, :2])).query_nearest(
        lattice, max_distance=BANK, return_distance=True, all_matches=False)
    raised.ravel()[which] = missing[nearest] * np.clip((BANK - distance) / (BANK - 7), 0, 1)

    away = np.full(len(lattice), np.inf)
    (close, _), distance = shapely.STRtree(bridges).query_nearest(lattice, max_distance=ABUTMENT + HIGHEST / RAMP, return_distance=True, all_matches=False)
    away[close] = distance
    return np.maximum(0, raised - RAMP * np.maximum(0, away - ABUTMENT).reshape(raised.shape))


def through_junctions(roads: list[dict]) -> list[list[tuple[int, bool]]]:
    """The survey cuts streets at each junction. Join what goes straight on: for each whole street the roads in it, and whether they run backwards."""
    lines = [shapely.get_coordinates(shapely.geometry.shape(f["geometry"])) for f in roads]
    kept = [k for k, line in enumerate(lines) if len(line) > 1 and np.linalg.norm(np.diff(line, axis=0), axis=1).sum() > 0.5]
    meeting: dict[tuple, list[tuple[int, int]]] = {}
    for k in kept:
        for end in (0, -1):
            meeting.setdefault(tuple(np.round(lines[k][end], 1)), []).append((k, end))

    def leaving(k: int, end: int) -> np.ndarray:
        line = lines[k] if end == 0 else lines[k][::-1]
        far = np.linalg.norm(line - line[0], axis=1)
        ahead = line[np.argmax(far > min(6, far.max() * 0.99))] - line[0]
        return ahead / (np.linalg.norm(ahead) + 1e-9)

    follows: dict[tuple[int, int], tuple[int, int]] = {}
    for ends in meeting.values():
        ways = [leaving(*end) for end in ends]
        pairs = sorted((float(ways[i] @ ways[j]), i, j) for i in range(len(ends)) for j in range(i))
        for bend, i, j in pairs:
            if bend < -STRAIGHT and ends[i] not in follows and ends[j] not in follows and ends[i][0] != ends[j][0]:
                follows[ends[i]], follows[ends[j]] = ends[j], ends[i]

    done, streets = set(), []
    for start in [(k, end) for k in kept for end in (0, -1) if (k, end) not in follows] + [(k, 0) for k in kept]:  # then the rings
        if start[0] in done:
            continue
        pieces, at = [], start
        while at and at[0] not in done:
            k, end = at
            done.add(k)
            pieces.append((k, end != 0))
            at = follows.get((k, -1 if end == 0 else 0))
        streets.append(pieces)
    return streets


class Piece:
    """One surveyed road, with a point every STEP metres. A street lies on the lattice, a bridge has heights of its own."""

    def __init__(self, road: dict):
        self.name, self.raised, self.half = road["properties"]["cleabs"], level(road) > 0, width(road["properties"]) / 2
        surveyed = shapely.geometry.shape(road["geometry"])
        self.line = shapely.force_2d(surveyed)
        self.marks = np.arange(STEP / 2, max(self.line.length, STEP), STEP)  # from where the survey begins: the same from every cell
        self.first = 0  # number of its first height
        if self.raised:
            points = shapely.get_coordinates(surveyed, include_z=True)
            along = np.append(0, np.cumsum(np.linalg.norm(np.diff(points[:, :2], axis=0), axis=1)))
            self.surveyed = np.interp(self.marks, along, points[:, 2]) if points[:, 2].min() > -100 else None

    def spot(self, along: np.ndarray) -> np.ndarray:
        return shapely.get_coordinates(shapely.line_interpolate_point(self.line, np.clip(along, 0, self.line.length)))

    def weights(self, ground: "Window", along: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """The heights that the height there depends on, and what each of them counts."""
        if not self.raised:
            return ground.weights(self.spot(along))
        zero = np.zeros(len(along))
        if len(self.marks) == 1:
            return np.column_stack([zero + self.first, zero, zero, zero]).astype(int), np.column_stack([zero + 1, zero, zero, zero])
        k = np.clip(np.floor((along - self.marks[0]) / STEP).astype(int), 0, len(self.marks) - 2)
        u = (along - self.marks[k]) / STEP
        return np.column_stack([self.first + k, self.first + k + 1, k * 0, k * 0]), np.column_stack([1 - u, u, zero, zero])


def level_streets(ground: Window, roads: list[dict]) -> dict[str, np.ndarray]:
    """Least squares over the lattice points near streets and the heights of bridges: smooth along, level across, and otherwise as surveyed."""
    pieces = [Piece(road) for road in roads]
    size = ground.heights.size
    for piece in pieces:
        if piece.raised:
            piece.first, size = size, size + len(piece.marks)
    rows: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []  # heights, factors, wanted sum

    def known(points: np.ndarray) -> np.ndarray:
        """Inside the window, and surveyed."""
        inside = ((points > (ground.x + GRID, ground.y + GRID)) & (points < (ground.x + ground.size - GRID, ground.y + ground.size - GRID))).all(1)
        nodes, _ = ground.weights(points[inside])
        inside[inside] = ground.known.ravel()[nodes].all(1)
        return inside

    middles, sides, halves, owners = [], [], [], []
    start = np.append(ground.heights.ravel(), np.zeros(size - ground.heights.size))
    bend = (SHORTEST / (2 * np.pi)) ** 2 / (2 * STEP) ** 2
    for owner, street in enumerate(through_junctions(roads)):
        parts = [(pieces[k], backwards) for k, backwards in street]
        begins = np.append(0, np.cumsum([piece.line.length for piece, _ in parts]))
        ats, wants, sures = [], [], []
        for (piece, backwards), begin in zip(parts, begins):
            at = piece.marks
            spots = piece.spot(at)
            ahead = piece.spot(at + 1) - piece.spot(at - 1)
            ahead /= np.linalg.norm(ahead, axis=1, keepdims=True) + 1e-9
            side = np.column_stack([-ahead[:, 1], ahead[:, 0]])
            if piece.raised:
                want, sure = piece.surveyed if piece.surveyed is not None else np.full(len(at), np.nan), np.full(len(at), 0.3)
            else:
                sure = known(spots).astype(float)
                # The surveyed height of a street: the median across it, which ignores a bank or a quay along one side.
                near = np.clip(spots, (ground.x, ground.y), (ground.x + ground.size, ground.y + ground.size))
                want = np.median([ground.height(near + side * piece.half * share) for share in (-0.8, -0.4, 0, 0.4, 0.8)], 0)
                keep = sure > 0
                middles.append(spots[keep]), sides.append(side[keep]), halves.append(np.full(keep.sum(), piece.half)), owners.append(np.full(keep.sum(), owner))
            order = slice(None, None, -1 if backwards else 1)
            ats.append(begin + (piece.line.length - at if backwards else at)[order]), wants.append(want[order]), sures.append(sure[order])
        at, want, sure = (np.concatenate(part) for part in (ats, wants, sures))
        raised = np.concatenate([np.full(len(piece.marks), piece.raised) for piece, _ in parts])
        _land(at, want, sure, raised)

        def heights(along: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
            """Heights and factors at these distances, and whether they are known there."""
            nodes, share, good = np.zeros((len(along), 4), int), np.zeros((len(along), 4)), np.zeros(len(along), bool)
            which = np.clip(np.searchsorted(begins, along, side="right") - 1, 0, len(parts) - 1)
            for k, (piece, backwards) in enumerate(parts):
                here = np.flatnonzero((which == k) & (along >= 0) & (along <= begins[-1]))
                if len(here):
                    local = along[here] - begins[k]
                    local = piece.line.length - local if backwards else local
                    if not piece.raised:
                        here, local = (part[known(piece.spot(local))] for part in (here, local))
                    nodes[here], share[here] = piece.weights(ground, local)
                    good[here] = True
            return nodes, share, good

        nodes, share, good = heights(at)
        used = good & (sure > 0) & ~np.isnan(want)
        rows.append((nodes[used], share[used] * sure[used, None], want[used] * sure[used]))
        start[nodes[used & raised, 0]] = want[used & raised]
        around = [heights(at + d) for d in (-2 * STEP, 0, 2 * STEP)]
        good = around[0][2] & around[1][2] & around[2][2]
        rows.append((np.column_stack([part[0][good] for part in around]), np.column_stack([part[1][good] * k for part, k in zip(around, (bend, -2 * bend, bend))]), np.zeros(good.sum())))
    if not middles:
        return {}

    # Whatever meets at the end of a bridge has the same height there.
    ends: dict[tuple, list[tuple[Piece, float]]] = {}
    for piece in pieces:
        for along, point in ((0.0, piece.line.coords[0]), (piece.line.length, piece.line.coords[-1])):
            ends.setdefault(tuple(np.round(point, 1)), []).append((piece, along))
    for meeting in ends.values():
        raised = [k for k, (piece, _) in enumerate(meeting) if piece.raised]
        if raised:
            (one, there), *others = [meeting[raised[0]], *(end for k, end in enumerate(meeting) if k != raised[0])]
            nodes, share = one.weights(ground, np.array([there]))
            for other, along in others:
                if other.raised or known(other.spot(np.array([along])))[0]:
                    theirs = other.weights(ground, np.array([along]))
                    rows.append((np.column_stack([nodes, theirs[0]]), np.column_stack([share, -theirs[1]]) * 12, np.zeros(1)))

    middle, side, half, owner = (np.concatenate(part) for part in (middles, sides, halves, owners))
    tree = shapely.STRtree(shapely.points(middle))
    for reach in np.arange(1, 7 + SHOULDER, 2.0):
        for sign in (1, -1):
            points = middle + side * (sign * reach)
            good = np.flatnonzero((reach <= half + SHOULDER) & known(points))
            # Another street closer to this point: that one decides.
            closest = tree.nearest(shapely.points(points[good]))
            good = good[(owner[closest] == owner[good]) | (reach <= half[good])]
            here, there = ground.weights(middle[good]), ground.weights(points[good])
            strength = np.where(reach <= half[good] + 1, 2.0, 0.7)[:, None]
            rows.append((np.column_stack([here[0], there[0]]), np.column_stack([-here[1], there[1]]) * strength, np.zeros(len(good))))

    # How far each lattice point is from the edge of a street: free on the street, as surveyed from FOOT on.
    lattice = shapely.points(ground.lattice)
    (which, nearest), distance = tree.query_nearest(lattice, max_distance=FOOT + 20, return_distance=True, all_matches=False)
    edge = np.full(len(lattice), np.inf)
    edge[which] = distance - half[nearest]
    natural = np.zeros(size)
    natural[:len(lattice)] = np.clip((edge - SHOULDER + 1) / (FOOT - SHOULDER + 1), 0.02, 1) ** 2
    free = np.ones(size, bool)
    free[:len(lattice)] = (edge < FOOT) & ground.known.ravel()

    # Banks are even: each free point moves like the mean of its neighbours.
    count, inner = len(ground.heights), np.flatnonzero(free[:len(lattice)])
    row, column = np.divmod(inner, count)
    inner = inner[(row > 0) & (row < count - 1) & (column > 0) & (column < count - 1)]
    soft = 0.15
    nodes, share = np.column_stack([inner, inner - 1, inner + 1, inner - count, inner + count]), np.tile([soft, *[-soft / 4] * 4], (len(inner), 1))
    rows.append((nodes, share, (start[nodes] * share).sum(1)))

    found = solve(start, natural, free, rows)
    ground.heights = found[:len(lattice)].reshape(ground.heights.shape)
    decks = {}
    for piece in pieces:
        if piece.raised:
            along = np.concatenate([[0], piece.marks[piece.marks < piece.line.length], [piece.line.length]])
            nodes, share = piece.weights(ground, along)
            decks[piece.name] = np.column_stack([along, (found[nodes] * share).sum(1)])
    return decks


def _land(at: np.ndarray, want: np.ndarray, sure: np.ndarray, raised: np.ndarray):
    """Shift each bridge of a street to the ground at its ends, and do not trust the survey just before them."""
    ends = np.flatnonzero(np.diff(np.concatenate([[False], raised, [False]]).astype(int)))
    for first, last in ends.reshape(-1, 2):  # the bridge is first:last
        shore = []
        for inner, outer in ((first, np.arange(first - 1, -1, -1)), (last - 1, np.arange(last, len(at)))):
            stop = np.flatnonzero(raised[outer])
            outer = outer[:stop[0]] if len(stop) else outer
            away = np.abs(at[outer] - at[inner])
            outer, away = outer[sure[outer] > 0], away[sure[outer] > 0]
            firm = outer[away > UNSURE + STEP / 2]
            shore.append(np.mean(want[(firm if len(firm) else outer[-1:])[:3]]) if len(outer) else np.nan)
            if len(firm):
                sure[outer[away <= UNSURE + STEP / 2]] = 0
        bridge = slice(first, last)
        if np.isnan(want[bridge]).any():  # unknown altitude: straight from end to end
            both = np.array(shore)
            both = np.where(np.isnan(both), np.nanmean(both) if not np.isnan(both).all() else np.nan, both)
            want[bridge] = np.interp(at[bridge], (at[first], at[last - 1] + 1e-6), both)
            continue
        # The shift fades along the bridge, before the other end: from a neighbouring cell that end may be out of sight.
        fade = min(FADE, at[last - 1] - at[first] + 1e-6)
        shift = [(height - want[k], k) for height, k in zip(shore, (first, last - 1)) if abs(height - want[k]) < FAR]  # not a number: none
        for gap, k in shift:
            want[bridge] += gap * np.maximum(0, 1 - np.abs(at[bridge] - at[k]) / fade)


def solve(start: np.ndarray, natural: np.ndarray, free: np.ndarray, rows: list) -> np.ndarray:
    """Least squares by conjugate gradients on the free heights. Works on the change, so what nothing asks to move stays exactly as surveyed."""
    alike: dict[int, list] = {}  # thousands of small groups: joined by number of factors, which is far faster
    for row in rows:
        alike.setdefault(row[0].shape[1], []).append(row)
    size, number = free.sum(), np.cumsum(free) - 1
    keys, products = [np.arange(size) * (size + 1)], [natural[free] + 1e-9]
    rest = np.zeros(size)
    for group in alike.values():
        nodes, share, goal = (np.concatenate(part) for part in zip(*group))
        goal = goal - (start[nodes] * share).sum(1)
        share, nodes = share * free[nodes], np.maximum(number[nodes], 0)
        rest += np.bincount(nodes.ravel(), (share * goal[:, None]).ravel(), size)
        for part in range(0, len(nodes), 20000):  # in parts, to spare memory
            some = slice(part, part + 20000)
            pairs = nodes[some, :, None] * size + nodes[some, None, :]
            found, which = np.unique(pairs, return_inverse=True)
            keys.append(found)
            products.append(np.bincount(which.ravel(), (share[some, :, None] * share[some, None, :]).ravel()))
    keys, which = np.unique(np.concatenate(keys), return_inverse=True)
    factors = np.bincount(which, np.concatenate(products))
    row, column = np.divmod(keys, size)
    begins = np.searchsorted(row, np.arange(size))
    scale = factors[row == column]

    change = np.zeros(size)
    ready = rest / scale
    push, energy = ready.copy(), rest @ ready
    for _ in range(1000):
        pulled = np.add.reduceat(factors * push[column], begins)
        step = energy / (push @ pulled + 1e-30)
        change += step * push
        rest -= step * pulled
        ready = rest / scale
        if np.abs(ready).max() < 1e-6:
            break
        energy, last = rest @ ready, energy
        push = ready + push * (energy / last)
    found = start.copy()
    found[free] += change
    return found
