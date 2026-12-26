"""The page of Desktop Quest where the user picks a campaign: the game's own story, or one that somebody wrote.

It also shows what is wrong in the files, so an author can fix a line, press "Look again" and go on.
What a campaign is, is in quest_campaign.py.
"""
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor

import quest_campaign

TEXT, SOFT, GOOD, BAD, GOLD = QColor("#eef2fb"), QColor("#a4afc6"), QColor("#7dff9a"), QColor("#ff6b7a"), QColor("#ffd23f")
ROWS = 7 # On one page of the list
OURS = "The game's own story"


class ShelfPage:
    """The part of QuestBoard that shows the campaigns. page "shelf"; pick["campaign"]: the picked one's folder, or an empty text."""

    def new_shelf(self): self.campaigns, self.looked_at, self.shelf_page = [], "", 0

    def open_shelf(self):
        self.page, self.looked_at = "shelf", self.pick["campaign"]
        self.look_again()

    def look_again(self):
        self.campaigns = quest_campaign.find_all()
        if self.looked_at and not self.on_shelf(self.looked_at): self.looked_at = ""
        self.shelf_page = 0 if not self.looked_at else (1 + [c.id for c in self.campaigns].index(self.looked_at)) // ROWS
        self.wake()

    def on_shelf(self, id): return next((c for c in self.campaigns if c.id == id), None)

    def pick_campaign(self, id):
        campaign = self.on_shelf(id)
        if id and not (campaign and campaign.works): return
        self.pick.update(campaign=id, title=campaign.title if campaign else OURS)
        self.page = "title"
        self.wake()

    def make_own(self):
        """A copy of the example in the user's folder, to change it."""
        try: folder = quest_campaign.copy_example()
        except OSError as e:
            print(f"Quest Campaign Error: {type(e).__name__}")
            return self.show_message("That didn't work. The folder for campaigns can't be written to.")
        self.looked_at = folder.name
        self.look_again()

    def draw_shelf(self, painter):
        table = QRectF(self.table()).adjusted(16, 14, -16, -4)
        painter.fillRect(self.rect(), QColor(14, 15, 26))
        self.words(painter, QRectF(table.x(), table.y(), table.width() - 330, 40), "Pick a campaign", 26, GOLD, Qt.AlignmentFlag.AlignVCenter, bold=True)
        self.button(painter, QRectF(table.right() - 320, table.y(), 150, 38), "Make my own", self.make_own, size=14, color="#2c4a5c")
        self.button(painter, QRectF(table.right() - 160, table.y(), 160, 38), "Look again", self.look_again, note="After you changed a file", size=14)
        wide, y = min(400, table.width() * 0.4), table.y() + 54
        entries = [("", OURS, "Chapter 1, by Digit's makers", True)] + [(c.id, c.title, ("Yours" if c.is_own else "Came with Digit") + (f", by {c.about['author']}" if c.about.get("author") else "") if c.works else f"{len(c.problems)} thing{'s' if len(c.problems) > 1 else ''} to fix", c.works) for c in self.campaigns]
        pages = (len(entries) - 1) // ROWS + 1
        self.shelf_page = min(self.shelf_page, pages - 1)
        for id, title, note, works in entries[self.shelf_page * ROWS:][:ROWS]:
            box = QRectF(table.x(), y, wide, 52)
            self.plate(painter, box, QColor("#3b3f6e") if id == self.looked_at else QColor("#2b2f50") if box.contains(self.mouse) else QColor("#20233c"), GOLD if id == self.looked_at else QColor(255, 255, 255, 40), 8)
            self.words(painter, box.adjusted(14, 6, -10, 0), self.shorten(title, 15.5, wide - 26), 15.5, TEXT, bold=True)
            self.words(painter, box.adjusted(14, 28, -10, 0), self.shorten(note, 12.5, wide - 26, False), 12.5, SOFT if works else BAD)
            self.buttons.append((box, lambda i=id: setattr(self, "looked_at", i), True))
            y += 58
        if pages > 1: self.button(painter, QRectF(table.x(), y, wide, 32), f"More ({self.shelf_page + 1} of {pages})", lambda: setattr(self, "shelf_page", (self.shelf_page + 1) % pages), size=13)
        box = QRectF(table.x() + wide + 16, table.y() + 54, table.width() - wide - 16, self.height() - table.y() - 130)
        self.plate(painter, box, QColor("#20233c"), QColor(255, 255, 255, 40), 10)
        self.draw_campaign(painter, box.adjusted(20, 16, -20, -16), self.on_shelf(self.looked_at))
        self.button(painter, QRectF(table.x(), self.height() - 56, 130, 42), "Back", lambda: setattr(self, "page", "title"))
        self.button(painter, QRectF(table.right() - 130, self.height() - 56, 130, 42), "Esc Leave", self.leave)

    def shorten(self, text, size, wide, bold=True):
        while len(text) > 4 and self.wide_of(text, size, bold) > wide: text = text[:-4].rstrip() + "..."
        return text

    def draw_campaign(self, painter, area, campaign):
        """What is known about one, or what is wrong with it."""
        x, y, wide = area.x(), area.y(), area.width()
        def write(text, size, color, bold=False, gap=8):
            nonlocal y
            tall = self.tall_of(text, size, wide, bold)
            if y + tall > area.bottom() - 52: return False
            self.words(painter, QRectF(x, y, wide, tall + 4), text, size, color, bold=bold, wrap=True)
            y += tall + gap
            return True
        write(campaign.title if campaign else OURS, 20, GOLD, True)
        if not campaign: write("A courier disappears on the road to Castle Kernel. It gets darker from there. After chapter 1 the game goes on with new dungeons, stronger monsters and better things to find.", 14, TEXT)
        elif campaign.about.get("about"): write(campaign.about["about"], 14, TEXT, gap=12)
        if campaign:
            counts = [f"{len(entries)} {one if len(entries) == 1 else many}" for entries, one, many in ((campaign.scenes, "scene", "scenes"), (campaign.dungeons, "dungeon", "dungeons"), (campaign.people, "person", "people"), (campaign.monsters, "monster of its own", "monsters of its own"), (campaign.items, "item of its own", "items of its own"), (campaign.endings, "ending", "endings")) if entries]
            if counts and campaign.works: write(", ".join(counts), 12.5, SOFT, gap=12)
            lines = [(line, BAD) for line in campaign.problems] + [(line, SOFT) for line in campaign.notes]
            if campaign.problems: write("Fix these in the files, then press Look again:", 14, TEXT, True)
            elif campaign.notes and campaign.is_own: write("It works. You may want to look at this:", 14, TEXT, True)
            if campaign.problems or campaign.is_own:
                for number, (line, color) in enumerate(lines):
                    if y > area.bottom() - 100 or not write(line, 13, color, gap=5):
                        self.words(painter, QRectF(x, area.bottom() - 74, wide, 20), f"And {len(lines) - number} more.", 13, SOFT)
                        break
        self.words(painter, QRectF(x, area.bottom() - 46, wide - 220, 44), f"In {campaign.folder}" if campaign else f"New campaigns go into {quest_campaign.OWN}", 11.5, QColor("#7d86a0"), Qt.AlignmentFlag.AlignVCenter, wrap=True)
        self.button(painter, QRectF(area.right() - 200, area.bottom() - 44, 200, 44), "Play this one", lambda: self.pick_campaign(self.looked_at), not campaign or campaign.works, size=16, color="#2f7d4a")
