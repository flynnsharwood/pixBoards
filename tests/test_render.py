from html.parser import HTMLParser

from pixBoards.classes import Board
from pixBoards.create import breadcrumb, pagination, render_index, render_page
from pixBoards.media import MediaItem

CONFIG = {
    "padding": 3,
    "default_layout": "justified",
    "col_count": 4,
    "row_height": 200,
    "margin": 10,
    "lazy_loading": True,
}


class Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def find(self, tag, **attrs):
        return [
            a for t, a in self.tags if t == tag and all(a.get(k) == v for k, v in attrs.items())
        ]


def parse(html):
    c = Collector()
    c.feed(html)
    return c


def test_breadcrumb():
    assert breadcrumb("", 3) == [("index", "index.html")]
    assert breadcrumb("a_~b_~c", 3) == [
        ("index", "index.html"),
        ("a", "a_001.html"),
        ("b", "a_~b_001.html"),
        ("c", None),
    ]


def test_pagination_window_and_links():
    b = Board("x", "/o", [MediaItem(f"http://h/{i}.jpg") for i in range(30)]).paginate(1, 3)
    p = pagination(b.pages[14], 3)  # page 15 of 30
    assert [n for n, _ in p["pages"]] == list(range(10, 21))
    assert p["first"] == "x_001.html" and p["last"] == "x_030.html"
    assert p["prev"] == "x_014.html" and p["next"] == "x_016.html"
    first = pagination(b.pages[0], 3)
    assert first["first"] is None and first["prev"] is None
    single = Board("y", "/o", [MediaItem("http://h/a.jpg")]).paginate(5, 3)
    assert pagination(single.pages[0], 3) is None


def test_page_escapes_names_and_has_random_button():
    evil = 'x" onerror="alert(1)<b>.jpg'
    items = [
        MediaItem("http://h/1.jpg", width=200, height=100, hash="abc"),
        MediaItem("http://h/" + evil.replace(" ", "%20")),
        MediaItem("http://h/clip.webm"),
    ]
    board = Board("we'ird <board>", "/o", items * 3).paginate(4, 3)
    html = render_page(board.pages[0], CONFIG, "now")
    doc = parse(html)

    assert "<b>" not in html and 'onerror="alert' not in html
    imgs = [a for a in doc.find("img") if a.get("title")]  # gallery images, not the lightbox
    assert imgs[1]["alt"] == 'x" onerror="alert(1)<b>.jpg'  # escaped, then decoded by the parser
    assert doc.find("div", **{"class": "item", "data-ar": "2.0000"})
    assert doc.find("a", **{"data-copy": "abc"})
    assert doc.find("source", type="video/webm")
    assert doc.find("html", **{"data-palette": "pixboards"})  # the default
    assert parse(render_page(board.pages[0], {**CONFIG, "palette": "nord"}, "now")).find(
        "html", **{"data-palette": "nord"}
    )
    assert all(i.get("loading") == "lazy" for i in imgs)

    buttons = doc.find("button", **{"class": "random-page-btn"})
    assert len(buttons) == 2  # under the counts and in the pagination bar
    assert buttons[0]["data-prefix"] == "we'ird <board>_"
    assert buttons[0]["data-total"] == "3"
    assert doc.find("link", rel="next")[0]["href"] == "we%27ird%20%3Cboard%3E_002.html"
    assert doc.find("body")[0]["data-layout"] == "justified"


def test_single_page_has_no_random_button():
    board = Board("one", "/o", [MediaItem("http://h/a.jpg")]).paginate(10, 3)
    html = render_page(board.pages[0], CONFIG, "now")
    assert "random-page-btn" not in html


def test_index_tree():
    root = Board("r", "/o", [], dummy=True)
    child = Board("r_~c", "/o", [MediaItem("http://h/a.jpg")])
    root.nested_boards.append(child)
    html = render_index([root], CONFIG, "now")
    doc = parse(html)
    links = doc.find("a", **{"class": "link"})
    assert [a["href"] for a in links] == ["r_001.html", "r_~c_001.html"]
    assert "data-folder" in links[0] and "data-folder" not in links[1]
    assert doc.find("details")
    assert doc.find("input", id="boardSearch")
    assert "[1]" in html  # a folder counts the images of its nested boards
    assert not doc.find("img", **{"class": "thumb"})  # the tree has no thumbnails

    folder = doc.find("a", **{"class": "card folder"})
    board = doc.find("a", **{"class": "card"})
    assert [c["data-id"] for c in folder] == ["r"]
    assert [c["data-id"] for c in board] == ["r_~c"]
    assert board[0]["data-parent"] == "r" and board[0]["data-depth"] == "1"
    assert doc.find("img", src="http://h/a.jpg")  # the folder's cover comes from its child
    assert doc.find("section", **{"class": "board-cards", "data-root": ""})


class Levels(HTMLParser):
    """Card ids per level and the card-location texts."""

    def __init__(self):
        super().__init__()
        self.levels, self.locations, self._in_location = [], [], False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("class") == "cards-level":
            self.levels.append([])
        elif tag == "a" and a.get("class") in ("card", "card folder"):
            self.levels[-1].append(a["data-id"])
        self._in_location = a.get("class") == "card-location"

    def handle_data(self, data):
        if self._in_location:
            self.locations.append(data)
            self._in_location = False


def test_index_cards_grouped_by_level():
    top = Board("r", "/o", [], dummy=True)
    child = Board("r_~c", "/o", [MediaItem("http://h/a.jpg")])
    grandchild = Board("r_~c_~g", "/o", [MediaItem("http://h/b.jpg")])
    child.nested_boards.append(grandchild)
    top.nested_boards.append(child)
    other = Board("s", "/o", [MediaItem("http://h/s.jpg")])
    html = render_index([top, other], CONFIG, "now")
    doc = Levels()
    doc.feed(html)
    assert doc.levels == [["r", "s"], ["r_~c"], ["r_~c_~g"]]
    assert html.count('class="level-label"') == 2  # a break before each deeper level
    assert doc.locations == ["index", "index", "r", "r › c"]


def test_sub_index_shows_its_children():
    folder = Board("r", "/o", [], dummy=True)
    child = Board("r_~c", "/o", [MediaItem("http://h/a.jpg")])
    folder.nested_boards.append(child)
    doc = parse(render_index(folder.nested_boards, CONFIG, "now", board=folder))
    card = doc.find("a", **{"class": "card"})[0]
    assert card["data-parent"] == "r"
    assert doc.find("section", **{"class": "board-cards", "data-root": "r"})


def test_cover_images_and_total():
    root = Board("r", "/o", [MediaItem("http://h/v.mp4"), MediaItem("http://h/a.jpg")])
    root.nested_boards = [
        Board("r_~c", "/o", [MediaItem(f"http://h/c{i}.jpg") for i in range(3)]),
    ]
    assert root.total_imgs == 5
    assert [i.src for i in root.cover_images(3)] == [
        "http://h/a.jpg",
        "http://h/c0.jpg",
        "http://h/c1.jpg",
    ]
    assert root.first_image().src == "http://h/a.jpg"


def test_folder_cover_takes_one_image_per_board_in_turn():
    folder = Board("f", "/o", [], dummy=True)
    folder.nested_boards = [
        Board("f_~a", "/o", [MediaItem(f"http://h/a{i}.jpg") for i in range(3)]),
        Board("f_~b", "/o", [MediaItem(f"http://h/b{i}.jpg") for i in range(3)]),
    ]
    assert [i.src for i in folder.cover_images(3)] == [
        "http://h/a0.jpg",
        "http://h/b0.jpg",
        "http://h/a1.jpg",
    ]


def test_index_card_counts_are_pluralised():
    folder = Board("f", "/o", [], dummy=True)
    folder.nested_boards = [Board("f_~a", "/o", [MediaItem("http://h/a.jpg")])]
    html = render_index([folder], CONFIG, "now")
    assert "1 image · 1 board<" in html


def test_pinterest_source_links():
    items = [
        MediaItem("http://h/pinterest_111.jpg"),
        MediaItem("http://h/other.jpg"),
        MediaItem("http://h/pinterest_222_5.mp4"),
    ]
    board = Board("b", "/o", items).paginate(10, 3)
    doc = parse(render_page(board.pages[0], CONFIG, "now"))
    sources = [a.get("data-source") for a in doc.find("div", **{"class": "item"})]
    assert sources == [
        "https://www.pinterest.com/pin/111/",
        None,
        "https://www.pinterest.com/pin/222/",
    ]
    badges = doc.find("a", **{"class": "source-badge"})
    assert [b["href"] for b in badges] == [
        "https://www.pinterest.com/pin/111/",
        "https://www.pinterest.com/pin/222/",
    ]
    assert all(b["rel"] == "noopener noreferrer" and b["target"] == "_blank" for b in badges)
    assert doc.find("input", id="sourceLinksInput")
    assert doc.find("body")[0]["data-source-links"] == "false"  # off unless configured
    on = parse(render_page(board.pages[0], {**CONFIG, "source_links": True}, "now"))
    assert on.find("body")[0]["data-source-links"] == "true"


def test_no_pinterest_toggle_without_pins():
    board = Board("b", "/o", [MediaItem("http://h/other.jpg")]).paginate(10, 3)
    html = render_page(board.pages[0], CONFIG, "now")
    assert "sourceLinksInput" not in html and "data-source=" not in html
