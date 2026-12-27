"""Ein Fenster mit den üblichen Bedienelementen, in GTK 3 oder Qt. Aufruf: fenster.py gtk3 oder fenster.py qt"""

import sys

if sys.argv[1] == "gtk3":
    import gi

    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk

    window = Gtk.Window(default_width=620, default_height=460)
    window.set_titlebar(Gtk.HeaderBar(title="Programm in GTK 3", show_close_button=True))
    book = Gtk.Notebook(margin=12)
    box = Gtk.Box(orientation=1, spacing=12, margin=16)
    row = Gtk.Box(spacing=8)
    primary = Gtk.Button(label="Übernehmen")
    primary.get_style_context().add_class("suggested-action")
    for widget in (Gtk.Button(label="Knopf"), primary, Gtk.Button(label="Gesperrt", sensitive=False), Gtk.Switch(active=True, valign=3), Gtk.CheckButton(label="Häkchen", active=True), Gtk.RadioButton(label="Auswahl")):
        row.add(widget)
    scale = Gtk.Scale.new_with_range(0, 0, 100, 1)
    scale.set_value(60)
    listing = Gtk.ListBox()
    for text in ("Erste Zeile", "Gewählte Zeile", "Dritte Zeile"):
        listing.add(Gtk.Label(label=text, xalign=0, margin=8))
    for widget in (row, Gtk.Entry(text="Eingabefeld"), scale, Gtk.ProgressBar(fraction=0.4), listing):
        box.add(widget)
    book.append_page(box, Gtk.Label(label="Allgemein"))
    book.append_page(Gtk.TextView(), Gtk.Label(label="Text"))
    window.add(book)
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    listing.select_row(listing.get_row_at_index(1))
    Gtk.main()
else:
    from PyQt6 import QtWidgets

    app = QtWidgets.QApplication(sys.argv)
    window = QtWidgets.QMainWindow()
    window.setWindowTitle("Programm in Qt")
    window.menuBar().addMenu("Datei")
    window.menuBar().addMenu("Bearbeiten")
    body = QtWidgets.QWidget()
    form = QtWidgets.QVBoxLayout(body)
    listing = QtWidgets.QListWidget()
    listing.addItems(["Erste Zeile", "Gewählte Zeile", "Dritte Zeile"])
    listing.setCurrentRow(1)
    check = QtWidgets.QCheckBox("Häkchen")
    check.setChecked(True)
    progress = QtWidgets.QProgressBar(value=40)
    for widget in (QtWidgets.QPushButton("Knopf"), QtWidgets.QLineEdit("Eingabefeld"), check, progress, listing):
        form.addWidget(widget)
    window.setCentralWidget(body)
    window.resize(560, 420)
    window.show()
    print(app.palette().window().color().name(), app.palette().highlight().color().name(), app.font().family(), flush=True)
    app.exec()
