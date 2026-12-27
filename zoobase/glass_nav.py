"""Нижняя панель в духе «жидкого стекла»: плавающая капсула и «линза», перетекающая к выбранной вкладке.

Размытия того, что лежит под панелью, в Kivy нет (нужен отдельный шейдер и FBO, дорого на слабых телефонах),
поэтому стекло собрано из полупрозрачной заливки, блика сверху, яркой кромки и мягкой тени.
"""
from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.event import EventDispatcher
from kivy.graphics import Color, InstructionGroup, Line, RoundedRectangle
from kivy.graphics.texture import Texture
from kivy.metrics import dp
from kivy.properties import NumericProperty


def _sheen():
    """Вертикальный градиент: белый сверху, прозрачный с середины — блик на выпуклом стекле."""
    steps = 64
    pixels = b"".join(bytes((255, 255, 255, int(255 * max(0, (steps - 1 - i) / (steps - 1) - .45) / .55))) for i in range(steps))
    texture = Texture.create(size=(1, steps), colorfmt="rgba")
    texture.blit_buffer(pixels, colorfmt="rgba", bufferfmt="ubyte")
    return texture


class GlassNav(EventDispatcher):
    lens_x = NumericProperty(0)  # центр линзы
    lens_w = NumericProperty(0)

    def __init__(self, nav):
        super().__init__()
        self.nav, self.bar, self.sheen = nav, nav.ids.bottom_panel, _sheen()
        self.tabs = nav.ids.tab_manager
        self.group = InstructionGroup()
        self.bar.elevation = 0  # тень рисуем сами
        # фон панели лежит в основном холсте, а холсты вкладок идут за ним: группа встаёт между ними
        self.bar.canvas.insert(self.bar.canvas.indexof(nav.ids.tab_bar.canvas), self.group)
        self.bar.bind(pos=self.snap, size=self.snap)
        self.bind(lens_x=self.draw, lens_w=self.draw)
        nav.bind(on_switch_tabs=lambda *_: self.glide())
        App.get_running_app().bind(canvas_color=self.draw, link_color=self.draw)
        self.snap()

    def target(self):
        """(центр, ширина) линзы под текущей вкладкой: вкладки делят ширину панели поровну."""
        screens = self.tabs.screens
        slot = self.bar.width / max(len(screens), 1)
        index = screens.index(self.tabs.current_screen) if self.tabs.current_screen in screens else 0
        return self.bar.x + slot * (index + .5), min(slot - dp(12), dp(104))

    def snap(self, *_):
        Animation.cancel_all(self)
        self.lens_x, self.lens_w = self.target()
        self.draw()

    def glide(self):
        """Линза растягивается к новой вкладке с перелётом, затем упруго «собирается» обратно."""
        x, w = self.target()
        reach = abs(x - self.lens_x)
        Animation.cancel_all(self)
        (Animation(lens_x=x, d=.55, t="out_back")
         & (Animation(lens_w=w + reach * .55, d=.16, t="out_quad") + Animation(lens_w=w, d=.5, t="out_elastic"))
         ).start(self)

    def draw(self, *_):
        app, b, g = App.get_running_app(), self.bar, self.group
        dark = app.canvas_color[0] < .5
        x, y, w, h = b.x + dp(14), b.y + dp(10), b.width - dp(28), b.height - dp(20)
        g.clear()
        for k in range(5):  # мягкая тень: несколько расширяющихся слоёв
            s = dp(2) * k
            g.add(Color(0, 0, 0, .06) if dark else Color(.1, .25, .5, .03))
            g.add(RoundedRectangle(pos=(x - s, y - s - dp(3)), size=(w + 2 * s, h + 2 * s), radius=[h / 2 + s]))
        g.add(Color(1, 1, 1, .07 if dark else .55))
        g.add(RoundedRectangle(pos=(x, y), size=(w, h), radius=[h / 2]))
        g.add(Color(1, 1, 1, .09 if dark else .7))
        g.add(RoundedRectangle(pos=(x, y), size=(w, h), radius=[h / 2], texture=self.sheen))
        g.add(Color(1, 1, 1, .22 if dark else .95))
        g.add(Line(rounded_rectangle=(x, y, w, h, h / 2), width=dp(1)))

        lh, lx, ly = h - dp(6), self.lens_x - self.lens_w / 2, y + dp(3)
        g.add(Color(*app.link_color[:3], .3 if dark else .15))
        g.add(RoundedRectangle(pos=(lx, ly), size=(self.lens_w, lh), radius=[lh / 2]))
        g.add(Color(1, 1, 1, .16 if dark else .8))
        g.add(RoundedRectangle(pos=(lx, ly), size=(self.lens_w, lh), radius=[lh / 2], texture=self.sheen))
        g.add(Color(1, 1, 1, .35 if dark else 1))
        g.add(Line(rounded_rectangle=(lx, ly, self.lens_w, lh, lh / 2), width=dp(1)))
