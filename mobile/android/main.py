from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
import webbrowser


SITE_URL = "https://SEU-SITE-AQUI.com"


class EnemMobileApp(App):
    def build(self):
        layout = BoxLayout(orientation="vertical", padding=24, spacing=16)
        layout.add_widget(
            Label(
                text="ENEM IA PRO\nCorreção, Redação & Sincericídio",
                halign="center",
                font_size="20sp",
            )
        )
        btn = Button(
            text="Abrir Aplicativo ENEM IA PRO",
            size_hint=(1, 0.25),
            background_color=(0.95, 0.25, 0.37, 1),
        )
        btn.bind(on_press=lambda *_: webbrowser.open(SITE_URL))
        layout.add_widget(btn)
        return layout


if __name__ == "__main__":
    EnemMobileApp().run()
