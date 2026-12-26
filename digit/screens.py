"""How the screens are arranged, as set in the display settings, and the way between them.

Qt keeps each screen's corner in real pixels but its size in scaled ones, so with
display scaling there are gaps between neighbors. Everything here is in real pixels,
where the screens touch exactly as they do in the display settings.
"""
from collections import namedtuple

TOUCH = 4 # Pixels of rounding between screens that touch
INSIDE = 5 # Pixels from an edge that surely belong to that screen, also after rounding
LEFT, RIGHT, UP, DOWN = "left", "right", "up", "down"

# A way to the next screen: its side, the screen, and which part of the edge they share
Step = namedtuple("Step", "side place start end")


# Out of one side and in on the other: the screen to come in on, and 1 for going right or -1 for left
Round = namedtuple("Round", "place direction")


class Place(namedtuple("Place", "screen left top width height scale")):
    """One screen."""
    right = property(lambda self: self.left + self.width)
    bottom = property(lambda self: self.top + self.height)

    def contains(self, x, y):
        return self.left <= x < self.right and self.top <= y < self.bottom

    def clamp(self, x, y):
        """The closest point that is safely on this screen."""
        return max(self.left + INSIDE, min(self.right - INSIDE, x)), max(self.top + INSIDE, min(self.bottom - INSIDE, y))

    def to_real(self, x, y):
        return self.left + (x - self.left) * self.scale, self.top + (y - self.top) * self.scale

    def to_scaled(self, x, y):
        return self.left + (x - self.left) / self.scale, self.top + (y - self.top) / self.scale


def arrange(qt_screens):
    places = []
    for screen in qt_screens:
        area, scale = screen.geometry(), screen.devicePixelRatio()
        places.append(Place(screen, area.x(), area.y(), area.width() * scale, area.height() * scale, scale))
    return places


def steps_from(here, places):
    """The screens that touch this one."""
    steps = []
    for there in places:
        if there is here: continue
        top, bottom = max(here.top, there.top), min(here.bottom, there.bottom)
        left, right = max(here.left, there.left), min(here.right, there.right)
        if bottom - top > TOUCH:
            if abs(there.left - here.right) <= TOUCH: steps.append(Step(RIGHT, there, top, bottom))
            if abs(there.right - here.left) <= TOUCH: steps.append(Step(LEFT, there, top, bottom))
        if right - left > TOUCH:
            if abs(there.bottom - here.top) <= TOUCH: steps.append(Step(UP, there, left, right))
            if abs(there.top - here.bottom) <= TOUCH: steps.append(Step(DOWN, there, left, right))
    return steps


def find_route(here, goal, places):
    """The steps to another screen, through as few screens as possible. None if they don't connect."""
    routes, seen = [(here, [])], [here]
    for place, route in routes: # Grows while it runs
        if place is goal: return route
        for step in steps_from(place, places):
            if step.place not in seen:
                seen.append(step.place)
                routes.append((step.place, route + [step]))
    return None


def by_size(places):
    """Smallest to largest as they stand in the room, to tell a television from a laptop."""
    def area(place):
        size = place.screen.physicalSize()
        return size.width() * size.height()
    return sorted(places, key=area)


def far_end(here, side, places):
    """The last screen on that side, going from neighbor to neighbor."""
    seen = [here]
    while True:
        steps = [step for step in steps_from(here, places) if step.side == side and step.place not in seen]
        if not steps: return here
        here = max(steps, key=lambda step: step.end - step.start).place
        seen.append(here)


def side_of(here, there):
    """Roughly where another screen is, seen from this one."""
    dx = (there.left + there.right - here.left - here.right) / (here.width + there.width)
    dy = (there.top + there.bottom - here.top - here.bottom) / (here.height + there.height)
    if abs(dx) >= abs(dy): return RIGHT if dx > 0 else LEFT
    return DOWN if dy > 0 else UP


def fly_through(x, y, route, margin):
    """Points to fly through, one on each side of every edge, so the middle never leaves the screens."""
    points = []
    for side, place, start, end in route:
        room = min(margin, (end - start) / 2 - 1)
        if side in (LEFT, RIGHT):
            y = max(start + room, min(end - room, y))
            edge = place.left if side == RIGHT else place.right
            outward = 1 if side == RIGHT else -1
            points += [(edge - INSIDE * outward, y), (edge + INSIDE * outward, y)]
            x = edge + INSIDE * outward
        else:
            x = max(start + room, min(end - room, x))
            edge = place.top if side == DOWN else place.bottom
            outward = 1 if side == DOWN else -1
            points += [(x, edge - INSIDE * outward), (x, edge + INSIDE * outward)]
            y = edge + INSIDE * outward
    return points


def nearest(x, y, places):
    """The screen closest to a point, and the closest point on it."""
    def closest(place):
        return place.clamp(x, y)
    place = min(places, key=lambda p: (closest(p)[0] - x) ** 2 + (closest(p)[1] - y) ** 2)
    return place, closest(place)


def describe(here, places, main):
    """Tells the user what Digit knows about the screens."""
    if len(places) == 1: return "I see one screen, and I'm on it."
    where = {LEFT: "to my left", RIGHT: "to my right", UP: "above me", DOWN: "below me"}
    others = [("the main one" if p.screen is main else "one") + f" is {where[side_of(here, p)]}" for p in places if p is not here]
    others = others[0] if len(others) == 1 else ", ".join(others[:-1]) + " and " + others[-1]
    mine = "the main one" if here.screen is main else "a side one"
    return f"I see {len(places)} screens. I'm on {mine}, and {others}."
